"""Async live website auditing: robots.txt-compliant multi-page crawl, DNS MX/SPF/DMARC, and signal extraction."""

import asyncio
from datetime import datetime, timezone
import re
import time
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from cachetools import TTLCache
import dns.resolver
import httpx

from app.config import settings


EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}")
YEAR_RE = re.compile(r"(?:©|&copy;|copyright)\s*(19\d{2}|20[0-2]\d)(?:\s*[-–]\s*(20[0-2]\d))?", re.IGNORECASE)

TECH_SIGNATURES = {
    "WordPress": ("wp-content", "wp-includes"),
    "Shopify": ("cdn.shopify.com", "shopify-section"),
    "Next.js": ("_next/static", "__next_data__"),
    "React": ("react-dom", "data-reactroot"),
    "Webflow": ("webflow.js", "w-webflow-badge"),
    "Wix": ("wixstatic.com", "wix.com"),
    "HubSpot": ("js.hs-scripts.com", "hsforms"),
    "Salesforce": ("force.com", "pardot"),
    "Stripe": ("js.stripe.com",),
    "Cloudflare": ("cloudflareinsights.com", "cdn-cgi"),
}

ANALYTICS_MARKERS = (
    "googletagmanager.com",
    "google-analytics.com",
    "gtag(",
    "plausible.io",
    "posthog",
    "segment.com",
    "mixpanel",
    "hotjar",
)

IGNORED_EMAIL_DOMAINS = ("sentry.io", "example.com", "wixpress.com", "w3.org")

BOT_USER_AGENT = "SmartVerifyBot"
SUBPAGE_KEYWORDS = ("contact", "about", "team", "leadership")
FALLBACK_SUBPAGES = ("/contact", "/about")
MAX_SUBPAGES = 2

ROLE_MAILBOXES = {
    "info", "contact", "hello", "sales", "support", "admin", "office", "team", "help",
    "enquiries", "inquiries", "marketing", "billing", "careers", "jobs", "hr", "service",
    "customerservice", "noreply", "no-reply", "webmaster", "press", "media", "accounts",
}


class DomainCache:
    """In-memory TTL cache with optional hit/miss counters (Redis-compatible interface)."""

    def __init__(self, maxsize: int = 512, ttl: int = settings.cache_ttl_seconds) -> None:
        self._cache: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=maxsize, ttl=ttl)
        self.hits = 0
        self.misses = 0

    def get(self, domain: str) -> dict[str, Any] | None:
        value = self._cache.get(domain)
        if value is not None:
            self.hits += 1
            return value
        self.misses += 1
        return None

    def set(self, domain: str, payload: dict[str, Any]) -> None:
        self._cache[domain] = payload

    def clear(self) -> None:
        self._cache.clear()


domain_cache = DomainCache()


def validate_email_syntax(email: str | None) -> bool:
    """Return True if an email string matches standard RFC-like address syntax."""
    if not email:
        return False
    return bool(re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", email.strip()))


def classify_email_type(email: str | None) -> str:
    """Classify an address as a direct person inbox, a shared role inbox, or none."""
    if not email or not validate_email_syntax(email):
        return "none"
    local = email.strip().split("@", 1)[0].lower()
    # Catch compound shared inboxes such as customer.service@ or sales-team@ as well.
    tokens = [t for t in re.split(r"[._+-]", local) if t]
    return "role" if local in ROLE_MAILBOXES or any(t in ROLE_MAILBOXES for t in tokens) else "direct"


def pick_best_email(emails: list[str]) -> str | None:
    """Prefer a direct decision-maker address over a shared role inbox."""
    for addr in emails:
        if classify_email_type(addr) == "direct":
            return addr
    return emails[0] if emails else None


def classify_mail_provider(mx_hosts: list[str]) -> str | None:
    """Map MX hostnames to recognizable corporate email providers."""
    joined = " ".join(mx_hosts).lower()
    if not joined:
        return None
    if "google.com" in joined or "googlemail.com" in joined:
        return "Google Workspace"
    if "outlook.com" in joined or "protection.outlook" in joined:
        return "Microsoft 365"
    if "pphosted.com" in joined:
        return "Proofpoint"
    if "mimecast.com" in joined:
        return "Mimecast"
    if "zoho." in joined:
        return "Zoho Mail"
    return mx_hosts[0].rstrip(".")


def lookup_mx_sync(domain: str) -> tuple[bool, str | None]:
    """Perform a DNS MX query to verify whether a domain accepts email."""
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3.0
    resolver.timeout = 2.0
    try:
        answers = resolver.resolve(domain, "MX")
        hosts = sorted((r.preference, str(r.exchange).lower()) for r in answers)
        host_names = [h[1] for h in hosts]
        return (len(host_names) > 0, classify_mail_provider(host_names))
    except Exception:
        return (False, None)


def lookup_email_auth_sync(domain: str) -> tuple[bool, bool, str | None]:
    """Query DNS TXT records for SPF and DMARC (email deliverability & anti-spoofing posture)."""
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 3.0
    resolver.timeout = 2.0

    def _txt(name: str) -> list[str]:
        try:
            return [b"".join(r.strings).decode("utf-8", "ignore") for r in resolver.resolve(name, "TXT")]
        except Exception:
            return []

    spf_valid = any(t.lower().startswith("v=spf1") for t in _txt(domain))
    dmarc_policy: str | None = None
    for record in _txt(f"_dmarc.{domain}"):
        if record.lower().startswith("v=dmarc1"):
            match = re.search(r"\bp=(\w+)", record, re.IGNORECASE)
            dmarc_policy = match.group(1).lower() if match else "none"
            break
    return spf_valid, dmarc_policy is not None, dmarc_policy


def find_contact_subpages(html: str, base_url: str, domain: str) -> list[str]:
    """Find same-site contact/about pages linked from the homepage (fallback to common paths)."""
    soup = BeautifulSoup(html, "html.parser")
    site = domain.removeprefix("www.")
    found: list[str] = []
    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        if href.startswith(("mailto:", "tel:", "#", "javascript:")):
            continue
        absolute = urljoin(base_url, href).split("#")[0]
        parsed = urlparse(absolute)
        if (parsed.hostname or "").lower().removeprefix("www.") != site:
            continue
        path = parsed.path.lower()
        text = anchor.get_text(" ", strip=True).lower()
        if path not in ("", "/") and any(kw in path or kw in text for kw in SUBPAGE_KEYWORDS) and absolute not in found:
            found.append(absolute)
        if len(found) >= MAX_SUBPAGES:
            return found
    for path in FALLBACK_SUBPAGES:
        if len(found) >= MAX_SUBPAGES:
            break
        if not any(urlparse(u).path.lower().startswith(path) for u in found):
            found.append(urljoin(base_url, path))
    return found[:MAX_SUBPAGES]


async def fetch_robots(client: httpx.AsyncClient, base_url: str) -> RobotFileParser | None:
    """Download and parse robots.txt; None means no robots.txt was published (crawling allowed)."""
    try:
        resp = await client.get(urljoin(base_url, "/robots.txt"))
    except Exception:
        return None
    if resp.status_code >= 400 or "html" in resp.headers.get("content-type", "").lower():
        return None
    return _parse_robots_allowed(resp.text)


def _parse_robots_allowed(robots_txt: str) -> RobotFileParser:
    """Parse robots.txt text into a parser that answers can_fetch(agent, url)."""
    parser = RobotFileParser()
    parser.parse(robots_txt.splitlines())
    return parser


def merge_signals(primary: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Merge contact signals scraped from a subpage into the homepage signals."""
    for key, limit in (("scraped_emails", 5), ("scraped_phones", 3)):
        for item in extra.get(key) or []:
            if item not in primary[key] and len(primary[key]) < limit:
                primary[key].append(item)
    primary["linkedin_url"] = primary.get("linkedin_url") or extra.get("linkedin_url")
    primary["has_careers_page"] = bool(primary.get("has_careers_page") or extra.get("has_careers_page"))
    return primary


def parse_html_signals(html: str, domain: str) -> dict[str, Any]:
    """Extract live contacts, tech stack, copyright year, and growth/M&A signals from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    lower_html = html.lower()

    title = soup.title.get_text(" ", strip=True)[:300] if soup.title else None
    meta_desc = None
    desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if desc_tag and desc_tag.get("content"):
        meta_desc = str(desc_tag["content"]).strip()[:500]

    # Emails from mailto links + visible text
    found_emails: list[str] = []
    for link in soup.select("a[href^='mailto:']"):
        addr = link["href"].replace("mailto:", "").split("?")[0].strip()
        if validate_email_syntax(addr) and addr.lower() not in found_emails:
            found_emails.append(addr.lower())
    text_blob = soup.get_text(" ", strip=True)
    for match in EMAIL_RE.findall(text_blob):
        low = match.lower()
        if not any(bad in low for bad in IGNORED_EMAIL_DOMAINS) and low not in found_emails:
            found_emails.append(low)
        if len(found_emails) >= 5:
            break

    # Phones
    found_phones: list[str] = []
    for match in PHONE_RE.findall(text_blob):
        cleaned = " ".join(match.split())
        if cleaned not in found_phones:
            found_phones.append(cleaned)
        if len(found_phones) >= 3:
            break

    # LinkedIn URL
    linkedin_url = None
    has_careers = False
    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        href_low = href.lower()
        anchor_text = anchor.get_text(" ", strip=True).lower()
        if not linkedin_url and "linkedin.com/company" in href_low:
            linkedin_url = href
        if any(kw in href_low or kw in anchor_text for kw in ("/careers", "/jobs", "we're hiring", "join our team", "open positions")):
            has_careers = True

    # Tech stack & analytics
    tech_stack = [
        name
        for name, markers in TECH_SIGNATURES.items()
        if any(marker in lower_html for marker in markers)
    ]
    has_analytics = any(marker in lower_html for marker in ANALYTICS_MARKERS)
    mobile_friendly = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}) is not None

    # Copyright year
    copyright_year = None
    year_matches = YEAR_RE.findall(text_blob)
    if year_matches:
        flat_years = [int(y) for tup in year_matches for y in (tup if isinstance(tup, tuple) else (tup,)) if y]
        if flat_years:
            copyright_year = max(flat_years)
    else:
        fallback_years = re.findall(r"(?:©|\(c\))\s*(20[0-2]\d)", text_blob, re.IGNORECASE)
        if fallback_years:
            copyright_year = max(int(y) for y in fallback_years)

    return {
        "scraped_title": title,
        "scraped_description": meta_desc,
        "scraped_emails": found_emails,
        "scraped_phones": found_phones,
        "linkedin_url": linkedin_url,
        "tech_stack": tech_stack,
        "has_analytics": has_analytics,
        "has_careers_page": has_careers,
        "copyright_year": copyright_year,
        "mobile_friendly": mobile_friendly,
    }


def derive_transformation_signals(audit: dict[str, Any], year_founded: int | None) -> tuple[str, list[str]]:
    """Classify Caprae-style post-acquisition AI/digital upside from live audit findings."""
    tags: list[str] = []
    upside_points = 0

    if audit.get("verification_status") == "verified":
        tags.append("Live Site Verified")
    elif audit.get("verification_status") == "unreachable":
        tags.append("Site Unreachable")

    if audit.get("mx_valid"):
        tags.append(f"MX Valid ({audit.get('mail_provider') or 'Active'})")
    else:
        tags.append("No Valid MX")
    if audit.get("spf_valid") and audit.get("dmarc_valid"):
        tags.append("SPF + DMARC Protected")
    elif audit.get("mx_valid"):
        tags.append("Weak Email Security (SPF/DMARC)")

    if audit.get("verification_status") == "verified":
        tags.append("robots.txt Respected" if audit.get("robots_allowed", True) else "robots.txt Restricted (skipped pages)")

    if audit.get("verification_status") == "verified":
        if not audit.get("ssl_valid"):
            tags.append("Missing HTTPS/SSL")
            upside_points += 2
        if not audit.get("mobile_friendly"):
            tags.append("Not Mobile-Optimized")
            upside_points += 1
        if not audit.get("has_analytics"):
            tags.append("No Web Analytics Detected")
            upside_points += 1
        tech = audit.get("tech_stack") or []
        if not tech or "WordPress" in tech or "Wix" in tech:
            tags.append("Legacy / Basic Web Stack")
            upside_points += 1
        c_year = audit.get("copyright_year")
        if c_year and c_year <= 2023:
            tags.append(f"Outdated Copyright ({c_year})")
            upside_points += 1
        if year_founded and year_founded <= 2010:
            tags.append("Established Business (15+ yrs)")
            upside_points += 1
        if audit.get("has_careers_page"):
            tags.append("Active Hiring Signal")
        if "HubSpot" in tech or "Salesforce" in tech:
            tags.append("CRM Mature")

    if audit.get("verification_status") != "verified":
        upside = "unknown"
    elif upside_points >= 3:
        upside = "high"
        tags.append("High Digital/AI Upside")
    elif upside_points >= 1:
        upside = "medium"
    else:
        upside = "low"

    return upside, tags


async def audit_domain(domain: str, year_founded: int | None = None, force_refresh: bool = False) -> tuple[dict[str, Any], bool]:
    """Audit a single domain live (HTTP + SSL + MX + HTML signals) with TTL caching."""
    if not force_refresh:
        cached = domain_cache.get(domain)
        if cached is not None:
            return cached, True
    else:
        domain_cache.misses += 1

    mx_task = asyncio.to_thread(lookup_mx_sync, domain)
    auth_task = asyncio.to_thread(lookup_email_auth_sync, domain)
    headers = {
        "User-Agent": f"Mozilla/5.0 (compatible; {BOT_USER_AGENT}/1.0)",
        "Accept": "text/html,application/xhtml+xml",
    }

    http_status: int | None = None
    response_ms: int | None = None
    ssl_valid = False
    html_text: str | None = None
    audit_error: str | None = None
    verification_status = "unreachable"
    final_url: str | None = None
    robots_allowed = True
    subpage_htmls: list[str] = []
    subpages_crawled = 0

    start = time.perf_counter()
    async with httpx.AsyncClient(
        timeout=settings.scrape_timeout_seconds,
        follow_redirects=True,
        headers=headers,
    ) as client:
        for scheme in ("https", "http"):
            try:
                resp = await client.get(f"{scheme}://{domain}")
                response_ms = int((time.perf_counter() - start) * 1000)
                http_status = resp.status_code
                ssl_valid = str(resp.url).startswith("https://")
                if resp.status_code < 400:
                    verification_status = "verified"
                    html_text = resp.text[:250_000]
                    final_url = str(resp.url)
                elif resp.status_code in (401, 403, 429):
                    # Site is alive but actively firewall/bot-protected
                    verification_status = "protected"
                else:
                    audit_error = f"HTTP {resp.status_code}"
                break
            except Exception as exc:
                audit_error = str(exc)[:180]

        # Ethical crawl: only follow /contact & /about pages that robots.txt allows.
        if html_text and final_url:
            robots = await fetch_robots(client, final_url)
            candidates = find_contact_subpages(html_text, final_url, domain)
            allowed = [u for u in candidates if robots is None or robots.can_fetch(BOT_USER_AGENT, u)]
            robots_allowed = len(allowed) == len(candidates)
            for url in allowed:
                try:
                    sub = await client.get(url)
                except Exception:
                    continue
                if sub.status_code < 400 and "html" in sub.headers.get("content-type", "text/html").lower():
                    subpage_htmls.append(sub.text[:250_000])
                    subpages_crawled += 1

    mx_valid, mail_provider = await mx_task
    spf_valid, dmarc_valid, dmarc_policy = await auth_task

    parsed: dict[str, Any] = {
        "scraped_title": None,
        "scraped_description": None,
        "scraped_emails": [],
        "scraped_phones": [],
        "linkedin_url": None,
        "tech_stack": [],
        "has_analytics": False,
        "has_careers_page": False,
        "copyright_year": None,
        "mobile_friendly": False,
    }
    if html_text:
        parsed = parse_html_signals(html_text, domain)
        for sub_html in subpage_htmls:
            parsed = merge_signals(parsed, parse_html_signals(sub_html, domain))

    result: dict[str, Any] = {
        "verification_status": verification_status,
        "http_status": http_status,
        "response_ms": response_ms,
        "ssl_valid": ssl_valid,
        "mx_valid": mx_valid,
        "mail_provider": mail_provider,
        "spf_valid": spf_valid,
        "dmarc_valid": dmarc_valid,
        "dmarc_policy": dmarc_policy,
        "robots_allowed": robots_allowed,
        "subpages_crawled": subpages_crawled,
        "audit_error": None if verification_status in ("verified", "protected") else audit_error,
        "last_verified_at": datetime.now(timezone.utc),
        **parsed,
    }
    upside, tags = derive_transformation_signals(result, year_founded)
    result["transformation_upside"] = upside
    result["signal_tags"] = tags

    domain_cache.set(domain, result)
    return result, False


async def audit_domains_batch(
    targets: list[tuple[int, str, int | None]],
    force_refresh: bool = False,
) -> list[tuple[int, dict[str, Any], bool]]:
    """Run bounded-concurrency live domain audits."""
    semaphore = asyncio.Semaphore(settings.max_concurrent_scrapes)

    async def _run(lead_id: int, domain: str, founded: int | None):
        async with semaphore:
            data, from_cache = await audit_domain(domain, founded, force_refresh=force_refresh)
            return lead_id, data, from_cache

    return await asyncio.gather(*(_run(lid, dom, yr) for lid, dom, yr in targets))
