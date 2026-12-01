"""Lead normalization, placeholder sanitization, and fuzzy deduplication."""

from difflib import SequenceMatcher
import json
import re
from typing import Any
from urllib.parse import urlparse


PLACEHOLDER_PATTERNS = (
    "unavailable",
    "missing",
    "not found",
    "no job title",
    "no keyword",
    "not mentioned",
    "not specified",
    "not disclosed",
    "n/a",
    "none",
    "null",
    "-",
)

CORP_SUFFIX_RE = re.compile(
    r"\b(inc\.?|incorporated|llc|l\.l\.c\.|corp\.?|corporation|ltd\.?|limited|co\.?|company|lp|llp|plc)\b",
    re.IGNORECASE,
)


def clean_field(value: Any) -> str | None:
    """Return stripped text or None when a value is a known scraper placeholder."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered in {"n/a", "na", "none", "null", "-", "--"}:
        return None
    if any(pat in lowered for pat in PLACEHOLDER_PATTERNS if len(pat) > 4):
        return None
    return text


def normalize_website(raw_url: str | None) -> str | None:
    """Ensure a website URL has an explicit http/https scheme."""
    cleaned = clean_field(raw_url)
    if not cleaned:
        return None
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return cleaned.rstrip("/")


def extract_domain(raw_url: str | None) -> str | None:
    """Extract canonical root host (without scheme, www., path, or port)."""
    url = normalize_website(raw_url)
    if not url:
        return None
    parsed = urlparse(url)
    host = (parsed.netloc or parsed.path).lower().strip()
    host = host.split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host or None


def normalize_company_name(name: str | None) -> str:
    """Normalize company name for fuzzy matching across legal suffixes."""
    cleaned = clean_field(name) or ""
    stripped = CORP_SUFFIX_RE.sub("", cleaned.lower())
    alnum = re.sub(r"[^a-z0-9\s]", " ", stripped)
    return " ".join(alnum.split())


def parse_int(value: Any) -> int | None:
    """Parse integer values safely from dirty CSV text."""
    cleaned = clean_field(value)
    if not cleaned:
        return None
    digits = re.sub(r"[^\d]", "", cleaned)
    return int(digits) if digits else None


def parse_revenue_millions(value: Any) -> float | None:
    """Convert revenue strings like '$18.5M' or '$8.0B' into millions float."""
    cleaned = clean_field(value)
    if not cleaned:
        return None
    match = re.search(r"([\d,.]+)\s*([kmbKMB])?", cleaned)
    if not match:
        return None
    num = float(match.group(1).replace(",", ""))
    suffix = (match.group(2) or "").upper()
    if suffix == "B":
        return round(num * 1000.0, 2)
    if suffix == "K":
        return round(num / 1000.0, 3)
    return round(num, 2)


def is_similar_company(norm_a: str, norm_b: str, threshold: float = 0.88) -> bool:
    """Check whether two normalized company names likely represent the same entity."""
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    return SequenceMatcher(None, norm_a, norm_b).ratio() >= threshold


def coalesce_text(existing: str | None, incoming: str | None) -> str | None:
    """Prefer the richer non-empty string when merging duplicate lead rows."""
    ex = clean_field(existing)
    inc = clean_field(incoming)
    if not ex:
        return inc
    if not inc:
        return ex
    return inc if len(inc) > len(ex) else ex


def merge_sources(existing: str | None, incoming: str | None) -> str | None:
    """Combine unique data-source labels cleanly."""
    parts: list[str] = []
    for raw in (existing, incoming):
        cleaned = clean_field(raw)
        if not cleaned:
            continue
        for token in re.split(r"[+,|]", cleaned):
            item = token.strip()
            if item and item not in parts:
                parts.append(item)
    return " + ".join(parts) if parts else None


def merge_csv_row_into_record(target: dict[str, Any], incoming: dict[str, Any]) -> None:
    """Merge an incoming normalized row into an existing canonical lead dictionary."""
    target["company_name"] = coalesce_text(target.get("company_name"), incoming.get("company_name")) or target["company_name"]
    target["website"] = target.get("website") or incoming.get("website")
    target["domain"] = target.get("domain") or incoming.get("domain")
    target["industry"] = coalesce_text(target.get("industry"), incoming.get("industry"))
    target["product_category"] = coalesce_text(target.get("product_category"), incoming.get("product_category"))
    target["business_type"] = coalesce_text(target.get("business_type"), incoming.get("business_type"))
    target["employees_count"] = max(target.get("employees_count") or 0, incoming.get("employees_count") or 0) or None
    target["revenue_text"] = coalesce_text(target.get("revenue_text"), incoming.get("revenue_text"))
    target["revenue_millions"] = target.get("revenue_millions") or incoming.get("revenue_millions")
    target["year_founded"] = target.get("year_founded") or incoming.get("year_founded")
    target["bbb_rating"] = coalesce_text(target.get("bbb_rating"), incoming.get("bbb_rating"))
    target["city"] = coalesce_text(target.get("city"), incoming.get("city"))
    target["state"] = coalesce_text(target.get("state"), incoming.get("state"))
    target["company_phone"] = coalesce_text(target.get("company_phone"), incoming.get("company_phone"))
    target["owner_name"] = coalesce_text(target.get("owner_name"), incoming.get("owner_name"))
    target["owner_title"] = coalesce_text(target.get("owner_title"), incoming.get("owner_title"))
    target["owner_email"] = coalesce_text(target.get("owner_email"), incoming.get("owner_email"))
    target["sources"] = merge_sources(target.get("sources"), incoming.get("sources"))

    aliases: list[str] = target.setdefault("merged_aliases", [])
    raw_name = incoming.get("company_name")
    if raw_name and raw_name not in aliases and raw_name != target["company_name"]:
        aliases.append(raw_name)
    target["merged_count"] = target.get("merged_count", 1) + 1


def normalize_csv_row(row: dict[str, Any]) -> dict[str, Any] | None:
    """Convert a raw CSV dict (SaaSquatch or generic B2B columns) into canonical fields."""
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}

    def pick(*keys: str) -> str | None:
        for key in keys:
            if key in lowered:
                val = clean_field(lowered[key])
                if val:
                    return val
        return None

    company = pick("company", "company_name", "company name", "name", "organization")
    raw_site = pick("website", "domain", "url", "company_website")
    domain = extract_domain(raw_site)
    website = f"https://{domain}" if domain else normalize_website(raw_site)

    if not company and not domain:
        return None
    if not company and domain:
        company = domain.split(".")[0].title()

    first = pick("owner's first name", "owner first name", "first_name", "first name")
    last = pick("owner's last name", "owner last name", "last_name", "last name")
    owner_full = pick("owner_name", "owner name", "contact_name", "contact name")
    if not owner_full and (first or last):
        owner_full = " ".join(part for part in (first, last) if part)

    rev_raw = pick("revenue", "annual revenue", "estimated revenue")
    return {
        "company_name": company,
        "normalized_name": normalize_company_name(company),
        "website": website,
        "domain": domain,
        "industry": pick("industry", "vertical", "sector"),
        "product_category": pick("product/service category", "product_category", "category", "description"),
        "business_type": pick("business type (b2b, b2b2c)", "business type", "business_type", "type"),
        "employees_count": parse_int(pick("employees count", "employees_count", "employees", "headcount")),
        "revenue_text": rev_raw,
        "revenue_millions": parse_revenue_millions(rev_raw),
        "year_founded": parse_int(pick("year founded", "year_founded", "founded")),
        "bbb_rating": pick("bbb rating", "bbb_rating"),
        "city": pick("city"),
        "state": pick("state", "region"),
        "company_phone": pick("company phone", "company_phone", "phone"),
        "owner_name": owner_full,
        "owner_title": pick("owner's title", "owner title", "owner_title", "title"),
        "owner_email": pick("owner's email", "owner email", "owner_email", "email"),
        "sources": pick("source", "sources"),
        "merged_count": 1,
        "merged_aliases": [],
    }


def deduplicate_rows(raw_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate raw rows by canonical domain first, then fuzzy normalized company name."""
    by_domain: dict[str, dict[str, Any]] = {}
    unique_records: list[dict[str, Any]] = []
    valid_count = 0

    for raw in raw_rows:
        norm = normalize_csv_row(raw)
        if not norm:
            continue
        valid_count += 1
        domain = norm.get("domain")
        if domain and domain in by_domain:
            merge_csv_row_into_record(by_domain[domain], norm)
            continue

        matched: dict[str, Any] | None = None
        for existing in unique_records:
            if is_similar_company(existing["normalized_name"], norm["normalized_name"]):
                # Only merge by name if neither has a conflicting distinct domain
                if not domain or not existing.get("domain") or domain == existing.get("domain"):
                    matched = existing
                    break

        if matched is not None:
            merge_csv_row_into_record(matched, norm)
            if domain and domain not in by_domain:
                by_domain[domain] = matched
        else:
            unique_records.append(norm)
            if domain:
                by_domain[domain] = norm

    duplicates_merged = max(0, valid_count - len(unique_records))
    return unique_records, duplicates_merged


def dump_json(value: Any) -> str:
    """Serialize list/dict fields consistently."""
    return json.dumps(value, ensure_ascii=False)
