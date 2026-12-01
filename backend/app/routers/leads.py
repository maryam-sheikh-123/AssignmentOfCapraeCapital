"""REST endpoints for lead ingestion, deduplication, live verification, scoring, and export."""

import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Lead
from app.schemas import (
    AddDomainRequest,
    CrmSyncRequest,
    DiscoverRequest,
    DiscoverResult,
    EnrichRequest,
    EnrichResult,
    ImportSummary,
    LeadOut,
    OutreachDraft,
    ScoringWeights,
    StatsOut,
)
from app.services.dedup import (
    coalesce_text,
    deduplicate_rows,
    dump_json,
    extract_domain,
    is_similar_company,
    merge_sources,
    normalize_company_name,
)
from app.services.discovery import discover_businesses
from app.services.enrichment import (
    audit_domain,
    audit_domains_batch,
    classify_email_type,
    domain_cache,
    pick_best_email,
    validate_email_syntax,
)
from app.services.outreach import build_outreach_draft
from app.services.scoring import score_lead


router = APIRouter(prefix="/api/leads", tags=["leads"])


def _load_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _lead_to_dict(lead: Lead) -> dict[str, Any]:
    return {
        "verification_status": lead.verification_status,
        "ssl_valid": lead.ssl_valid,
        "mx_valid": lead.mx_valid,
        "mail_provider": lead.mail_provider,
        "spf_valid": lead.spf_valid,
        "dmarc_valid": lead.dmarc_valid,
        "email_syntax_valid": lead.email_syntax_valid,
        "email_type": lead.email_type,
        "scraped_emails": _load_json(lead.scraped_emails_json, []),
        "scraped_phones": _load_json(lead.scraped_phones_json, []),
        "business_type": lead.business_type,
        "employees_count": lead.employees_count,
        "revenue_millions": lead.revenue_millions,
        "transformation_upside": lead.transformation_upside,
        "year_founded": lead.year_founded,
        "owner_name": lead.owner_name,
        "owner_email": lead.owner_email,
        "company_phone": lead.company_phone,
        "has_careers_page": lead.has_careers_page,
        "linkedin_url": lead.linkedin_url,
    }


def serialize_lead(lead: Lead) -> LeadOut:
    """Map SQLAlchemy Lead model to LeadOut schema."""
    return LeadOut(
        id=lead.id,
        company_name=lead.company_name,
        website=lead.website,
        domain=lead.domain,
        industry=lead.industry,
        product_category=lead.product_category,
        business_type=lead.business_type,
        employees_count=lead.employees_count,
        revenue_text=lead.revenue_text,
        revenue_millions=lead.revenue_millions,
        year_founded=lead.year_founded,
        bbb_rating=lead.bbb_rating,
        city=lead.city,
        state=lead.state,
        company_phone=lead.company_phone,
        owner_name=lead.owner_name,
        owner_title=lead.owner_title,
        owner_email=lead.owner_email,
        sources=lead.sources,
        merged_count=lead.merged_count,
        merged_aliases=_load_json(lead.merged_aliases_json, []),
        verification_status=lead.verification_status,
        http_status=lead.http_status,
        response_ms=lead.response_ms,
        ssl_valid=lead.ssl_valid,
        mx_valid=lead.mx_valid,
        mail_provider=lead.mail_provider,
        spf_valid=bool(lead.spf_valid),
        dmarc_valid=bool(lead.dmarc_valid),
        dmarc_policy=lead.dmarc_policy,
        email_syntax_valid=lead.email_syntax_valid,
        email_type=lead.email_type or "none",
        robots_allowed=lead.robots_allowed if lead.robots_allowed is not None else True,
        subpages_crawled=lead.subpages_crawled or 0,
        mobile_friendly=bool(lead.mobile_friendly),
        scraped_title=lead.scraped_title,
        scraped_description=lead.scraped_description,
        scraped_emails=_load_json(lead.scraped_emails_json, []),
        scraped_phones=_load_json(lead.scraped_phones_json, []),
        linkedin_url=lead.linkedin_url,
        tech_stack=_load_json(lead.tech_stack_json, []),
        copyright_year=lead.copyright_year,
        has_careers_page=lead.has_careers_page,
        has_analytics=lead.has_analytics,
        transformation_upside=lead.transformation_upside,
        signal_tags=_load_json(lead.signal_tags_json, []),
        audit_error=lead.audit_error,
        last_verified_at=lead.last_verified_at,
        score=lead.score,
        tier=lead.tier,
        score_breakdown=_load_json(lead.score_breakdown_json, {}),
        score_reasons=_load_json(lead.score_reasons_json, []),
        crm_synced=lead.crm_synced,
        crm_synced_at=lead.crm_synced_at,
    )


def _apply_scoring(lead: Lead, weights: ScoringWeights | None = None) -> None:
    scored = score_lead(_lead_to_dict(lead), weights)
    lead.score = scored["score"]
    lead.tier = scored["tier"]
    lead.score_breakdown_json = dump_json(scored["breakdown"])
    lead.score_reasons_json = dump_json(scored["reasons"])


def _apply_audit_to_lead(lead: Lead, audit: dict[str, Any]) -> None:
    lead.verification_status = audit["verification_status"]
    lead.http_status = audit.get("http_status")
    lead.response_ms = audit.get("response_ms")
    lead.ssl_valid = bool(audit.get("ssl_valid"))
    lead.mx_valid = bool(audit.get("mx_valid"))
    lead.mail_provider = audit.get("mail_provider")
    lead.spf_valid = bool(audit.get("spf_valid"))
    lead.dmarc_valid = bool(audit.get("dmarc_valid"))
    lead.dmarc_policy = audit.get("dmarc_policy")
    lead.robots_allowed = bool(audit.get("robots_allowed", True))
    lead.subpages_crawled = int(audit.get("subpages_crawled") or 0)
    lead.mobile_friendly = bool(audit.get("mobile_friendly"))
    lead.scraped_title = audit.get("scraped_title")
    lead.scraped_description = audit.get("scraped_description")
    scraped_emails = audit.get("scraped_emails") or []
    scraped_phones = audit.get("scraped_phones") or []
    lead.scraped_emails_json = dump_json(scraped_emails)
    lead.scraped_phones_json = dump_json(scraped_phones)
    lead.linkedin_url = lead.linkedin_url or audit.get("linkedin_url")
    lead.tech_stack_json = dump_json(audit.get("tech_stack") or [])
    lead.copyright_year = audit.get("copyright_year")
    lead.has_careers_page = bool(audit.get("has_careers_page"))
    lead.has_analytics = bool(audit.get("has_analytics"))
    lead.transformation_upside = audit.get("transformation_upside", "unknown")
    lead.signal_tags_json = dump_json(audit.get("signal_tags") or [])
    lead.audit_error = audit.get("audit_error")
    lead.last_verified_at = audit.get("last_verified_at")

    # Upgrade a missing or shared role inbox (info@) to a direct person email when the crawl found one.
    best_scraped = pick_best_email(scraped_emails)
    if best_scraped and (
        not lead.owner_email
        or (classify_email_type(lead.owner_email) == "role" and classify_email_type(best_scraped) == "direct")
    ):
        lead.owner_email = best_scraped
    if not lead.company_phone and scraped_phones:
        lead.company_phone = scraped_phones[0]
    lead.email_syntax_valid = validate_email_syntax(lead.owner_email) or bool(scraped_emails)
    lead.email_type = classify_email_type(lead.owner_email)


def _ingest_csv_text(csv_text: str, db: Session) -> ImportSummary:
    reader = csv.DictReader(io.StringIO(csv_text))
    raw_rows = list(reader)
    unique_records, intra_dups = deduplicate_rows(raw_rows)

    existing_leads = db.query(Lead).all()
    by_domain = {l.domain: l for l in existing_leads if l.domain}
    created_count = 0
    updated_count = 0

    for rec in unique_records:
        dom = rec.get("domain")
        match: Lead | None = by_domain.get(dom) if dom else None
        if match is None:
            for candidate in existing_leads:
                if is_similar_company(candidate.normalized_name, rec["normalized_name"]):
                    if not dom or not candidate.domain or dom == candidate.domain:
                        match = candidate
                        break

        if match is not None:
            match.company_name = coalesce_text(match.company_name, rec["company_name"]) or match.company_name
            match.website = match.website or rec.get("website")
            match.domain = match.domain or dom
            match.industry = coalesce_text(match.industry, rec.get("industry"))
            match.product_category = coalesce_text(match.product_category, rec.get("product_category"))
            match.business_type = coalesce_text(match.business_type, rec.get("business_type"))
            match.employees_count = max(match.employees_count or 0, rec.get("employees_count") or 0) or None
            match.revenue_text = coalesce_text(match.revenue_text, rec.get("revenue_text"))
            match.revenue_millions = match.revenue_millions or rec.get("revenue_millions")
            match.year_founded = match.year_founded or rec.get("year_founded")
            match.bbb_rating = coalesce_text(match.bbb_rating, rec.get("bbb_rating"))
            match.city = coalesce_text(match.city, rec.get("city"))
            match.state = coalesce_text(match.state, rec.get("state"))
            match.company_phone = coalesce_text(match.company_phone, rec.get("company_phone"))
            match.owner_name = coalesce_text(match.owner_name, rec.get("owner_name"))
            match.owner_title = coalesce_text(match.owner_title, rec.get("owner_title"))
            match.owner_email = coalesce_text(match.owner_email, rec.get("owner_email"))
            match.sources = merge_sources(match.sources, rec.get("sources"))
            match.email_syntax_valid = validate_email_syntax(match.owner_email)
            match.email_type = classify_email_type(match.owner_email)

            existing_aliases = _load_json(match.merged_aliases_json, [])
            for alias in rec.get("merged_aliases", []):
                if alias not in existing_aliases and alias != match.company_name:
                    existing_aliases.append(alias)
            if rec["company_name"] != match.company_name and rec["company_name"] not in existing_aliases:
                existing_aliases.append(rec["company_name"])
            match.merged_aliases_json = dump_json(existing_aliases)
            match.merged_count += rec.get("merged_count", 1)
            _apply_scoring(match)
            updated_count += 1
        else:
            lead = Lead(
                company_name=rec["company_name"],
                normalized_name=rec["normalized_name"],
                website=rec.get("website"),
                domain=dom,
                industry=rec.get("industry"),
                product_category=rec.get("product_category"),
                business_type=rec.get("business_type"),
                employees_count=rec.get("employees_count"),
                revenue_text=rec.get("revenue_text"),
                revenue_millions=rec.get("revenue_millions"),
                year_founded=rec.get("year_founded"),
                bbb_rating=rec.get("bbb_rating"),
                city=rec.get("city"),
                state=rec.get("state"),
                company_phone=rec.get("company_phone"),
                owner_name=rec.get("owner_name"),
                owner_title=rec.get("owner_title"),
                owner_email=rec.get("owner_email"),
                email_syntax_valid=validate_email_syntax(rec.get("owner_email")),
                email_type=classify_email_type(rec.get("owner_email")),
                sources=rec.get("sources"),
                merged_count=rec.get("merged_count", 1),
                merged_aliases_json=dump_json(rec.get("merged_aliases", [])),
            )
            _apply_scoring(lead)
            db.add(lead)
            existing_leads.append(lead)
            if dom:
                by_domain[dom] = lead
            created_count += 1

    db.commit()
    return ImportSummary(
        raw_rows=len(raw_rows),
        unique_leads_after_dedup=len(unique_records),
        duplicates_merged=intra_dups + updated_count,
        created_count=created_count,
        updated_count=updated_count,
    )


@router.get("", response_model=list[LeadOut])
def list_leads(
    search: str | None = Query(default=None),
    min_score: int = Query(default=0, ge=0, le=100),
    tier: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    verified_mx_only: bool = Query(default=False),
    industry: str | None = Query(default=None),
    upside: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Return deduplicated leads ranked by score with optional filters."""
    query = db.query(Lead)
    if min_score > 0:
        query = query.filter(Lead.score >= min_score)
    if tier and tier != "ALL":
        query = query.filter(Lead.tier == tier.upper())
    if verification_status and verification_status != "all":
        query = query.filter(Lead.verification_status == verification_status)
    if verified_mx_only:
        query = query.filter(Lead.mx_valid.is_(True))
    if industry and industry != "ALL":
        query = query.filter(Lead.industry == industry)
    if upside and upside != "all":
        query = query.filter(Lead.transformation_upside == upside)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (Lead.company_name.ilike(like))
            | (Lead.domain.ilike(like))
            | (Lead.industry.ilike(like))
            | (Lead.owner_name.ilike(like))
            | (Lead.city.ilike(like))
        )

    leads = query.order_by(Lead.score.desc(), Lead.merged_count.desc(), Lead.id.asc()).all()
    return [serialize_lead(lead) for lead in leads]


@router.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
    """Return dashboard KPIs and deduplication/cache savings."""
    total_unique = db.query(func.count(Lead.id)).scalar() or 0
    total_raw = db.query(func.coalesce(func.sum(Lead.merged_count), 0)).scalar() or 0
    verified = db.query(func.count(Lead.id)).filter(Lead.verification_status.in_(["verified", "protected"])).scalar() or 0
    mx_verified = db.query(func.count(Lead.id)).filter(Lead.mx_valid.is_(True)).scalar() or 0
    direct_emails = db.query(func.count(Lead.id)).filter(Lead.email_type == "direct").scalar() or 0
    unreachable = db.query(func.count(Lead.id)).filter(Lead.verification_status == "unreachable").scalar() or 0
    pending = db.query(func.count(Lead.id)).filter(Lead.verification_status == "pending").scalar() or 0
    high_priority = db.query(func.count(Lead.id)).filter(Lead.tier == "A").scalar() or 0
    high_upside = db.query(func.count(Lead.id)).filter(Lead.transformation_upside == "high").scalar() or 0
    avg_score = db.query(func.coalesce(func.avg(Lead.score), 0.0)).scalar() or 0.0

    return StatsOut(
        total_unique_leads=total_unique,
        total_raw_records=int(total_raw),
        duplicates_merged=max(0, int(total_raw) - total_unique),
        verified_count=verified,
        mx_verified_count=mx_verified,
        direct_email_count=direct_emails,
        unreachable_count=unreachable,
        pending_count=pending,
        high_priority_count=high_priority,
        high_upside_count=high_upside,
        avg_score=round(float(avg_score), 1),
        cache_hits=domain_cache.hits,
        cache_misses=domain_cache.misses,
    )


@router.get("/export")
def export_leads_csv(
    min_score: int = Query(default=0, ge=0, le=100),
    verified_mx_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """Stream deduplicated, enriched leads as a clean CSV download."""
    query = db.query(Lead)
    if min_score > 0:
        query = query.filter(Lead.score >= min_score)
    if verified_mx_only:
        query = query.filter(Lead.mx_valid.is_(True))
    leads = query.order_by(Lead.score.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Company",
        "Domain",
        "Industry",
        "Score",
        "Tier",
        "Verification Status",
        "SSL Valid",
        "MX Valid",
        "SPF Valid",
        "DMARC Valid",
        "Mail Provider",
        "Mobile Ready",
        "Robots Allowed",
        "Email Type",
        "Transformation Upside",
        "Tech Stack",
        "Signal Tags",
        "Owner Name",
        "Owner Title",
        "Owner Email",
        "Company Phone",
        "Duplicates Merged",
        "Sources",
    ])
    for lead in leads:
        writer.writerow([
            lead.company_name,
            lead.domain or "",
            lead.industry or "",
            lead.score,
            lead.tier,
            lead.verification_status,
            lead.ssl_valid,
            lead.mx_valid,
            lead.spf_valid,
            lead.dmarc_valid,
            lead.mail_provider or "",
            lead.mobile_friendly,
            lead.robots_allowed,
            lead.email_type,
            lead.transformation_upside,
            ", ".join(_load_json(lead.tech_stack_json, [])),
            ", ".join(_load_json(lead.signal_tags_json, [])),
            lead.owner_name or "",
            lead.owner_title or "",
            lead.owner_email or "",
            lead.company_phone or "",
            max(0, lead.merged_count - 1),
            lead.sources or "",
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="saasquatch_verified_leads.csv"'},
    )


@router.post("/import-sample", response_model=ImportSummary)
def import_sample_dataset(db: Session = Depends(get_db)):
    """Load the bundled sample B2B leads CSV (containing intentional duplicates & messy rows)."""
    path = Path(settings.sample_csv_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample dataset not found")
    return _ingest_csv_text(path.read_text(encoding="utf-8"), db)


@router.post("/upload-csv", response_model=ImportSummary)
async def upload_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Ingest and deduplicate any user-uploaded CSV lead file."""
    content = await file.read()
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = content.decode("latin-1")
    return _ingest_csv_text(csv_text, db)


@router.post("/add-domain", response_model=LeadOut)
async def add_and_verify_domain(payload: AddDomainRequest, db: Session = Depends(get_db)):
    """Add a single company domain and optionally run live verification + scraping immediately."""
    domain = extract_domain(payload.domain_or_url)
    if not domain or "." not in domain:
        raise HTTPException(status_code=400, detail="Please enter a valid domain or URL (e.g. stripe.com)")

    lead = db.query(Lead).filter(Lead.domain == domain).first()
    if lead is None:
        company_name = (payload.company_name or "").strip() or domain.split(".")[0].replace("-", " ").title()
        lead = Lead(
            company_name=company_name,
            normalized_name=normalize_company_name(company_name),
            website=f"https://{domain}",
            domain=domain,
            industry=(payload.industry or "").strip() or None,
            business_type="B2B",
            sources="Live Domain Lookup",
            merged_count=1,
        )
        db.add(lead)
        db.flush()

    if payload.verify_immediately:
        audit, _ = await audit_domain(domain, lead.year_founded, force_refresh=False)
        _apply_audit_to_lead(lead, audit)

    _apply_scoring(lead)
    db.commit()
    db.refresh(lead)
    return serialize_lead(lead)


@router.post("/discover", response_model=DiscoverResult)
async def discover_live_leads(payload: DiscoverRequest, db: Session = Depends(get_db)):
    """Scrape real businesses by industry + city via OpenStreetMap, deduplicate, and verify live."""
    discovered = await discover_businesses(payload.industry, payload.location, payload.limit)
    existing_leads = db.query(Lead).all()
    by_domain = {l.domain: l for l in existing_leads if l.domain}

    touched_leads: list[Lead] = []
    created_count = 0
    duplicates_merged = 0

    for item in discovered:
        dom = item.get("domain")
        norm_name = normalize_company_name(item["company_name"])
        match: Lead | None = by_domain.get(dom) if dom else None
        if match is None:
            for cand in existing_leads:
                if is_similar_company(cand.normalized_name, norm_name):
                    if not dom or not cand.domain or dom == cand.domain:
                        match = cand
                        break

        if match is not None:
            match.company_phone = coalesce_text(match.company_phone, item.get("phone"))
            match.city = coalesce_text(match.city, item.get("city"))
            match.state = coalesce_text(match.state, item.get("state"))
            match.sources = merge_sources(match.sources, "OpenStreetMap Live")
            match.merged_count += 1
            duplicates_merged += 1
            touched_leads.append(match)
        else:
            lead = Lead(
                company_name=item["company_name"],
                normalized_name=norm_name,
                website=item.get("website"),
                domain=dom,
                industry=payload.industry.strip().title(),
                business_type="B2B",
                city=item.get("city"),
                state=item.get("state"),
                company_phone=item.get("phone"),
                sources="OpenStreetMap Live",
                merged_count=1,
            )
            db.add(lead)
            db.flush()
            existing_leads.append(lead)
            if dom:
                by_domain[dom] = lead
            created_count += 1
            touched_leads.append(lead)

    if payload.verify_immediately:
        targets = [(l.id, l.domain, l.year_founded) for l in touched_leads if l.domain]
        if targets:
            audit_results = await audit_domains_batch(targets, force_refresh=False)
            audit_map = {lid: data for lid, data, _ in audit_results}
            for lead in touched_leads:
                if lead.id in audit_map:
                    _apply_audit_to_lead(lead, audit_map[lead.id])

    for lead in touched_leads:
        _apply_scoring(lead)
    db.commit()
    for lead in touched_leads:
        db.refresh(lead)

    return DiscoverResult(
        query=f"{payload.industry} in {payload.location}",
        discovered_count=len(discovered),
        created_count=created_count,
        duplicates_merged=duplicates_merged,
        leads=[serialize_lead(l) for l in touched_leads],
    )


@router.post("/enrich", response_model=EnrichResult)
async def enrich_leads(payload: EnrichRequest, db: Session = Depends(get_db)):
    """Run concurrent live HTTP, SSL, DNS/MX, and website signal audits on leads."""
    query = db.query(Lead).filter(Lead.domain.isnot(None))
    if payload.lead_ids:
        query = query.filter(Lead.id.in_(payload.lead_ids))
    leads = query.all()
    if not leads:
        return EnrichResult(processed=0, verified_live=0, unreachable=0, cache_hits=0)

    targets = [(lead.id, lead.domain, lead.year_founded) for lead in leads if lead.domain]
    results = await audit_domains_batch(targets, force_refresh=payload.force_refresh)

    lead_map = {lead.id: lead for lead in leads}
    verified_live = 0
    unreachable = 0
    cache_hits = 0

    for lead_id, audit, from_cache in results:
        lead = lead_map[lead_id]
        _apply_audit_to_lead(lead, audit)
        _apply_scoring(lead)
        if from_cache:
            cache_hits += 1
        if audit["verification_status"] in ("verified", "protected"):
            verified_live += 1
        elif audit["verification_status"] == "unreachable":
            unreachable += 1

    db.commit()
    return EnrichResult(
        processed=len(results),
        verified_live=verified_live,
        unreachable=unreachable,
        cache_hits=cache_hits,
    )


@router.post("/rescore", response_model=list[LeadOut])
def rescore_all_leads(weights: ScoringWeights, db: Session = Depends(get_db)):
    """Recalculate scores across all leads using user-customized ICP weights."""
    leads = db.query(Lead).all()
    for lead in leads:
        _apply_scoring(lead, weights)
    db.commit()
    ranked = db.query(Lead).order_by(Lead.score.desc(), Lead.id.asc()).all()
    return [serialize_lead(lead) for lead in ranked]


@router.get("/{lead_id}/outreach", response_model=OutreachDraft)
def get_lead_outreach(lead_id: int, db: Session = Depends(get_db)):
    """Return personalized cold email, LinkedIn message, call opener, and CRM JSON."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return build_outreach_draft(lead)


@router.post("/{lead_id}/crm-sync")
async def sync_lead_to_crm(lead_id: int, body: CrmSyncRequest, db: Session = Depends(get_db)):
    """Mark lead synced and optionally POST CRM JSON payload to a live webhook URL."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    draft = build_outreach_draft(lead)
    delivered_status: int | None = None
    if body.webhook_url and body.webhook_url.startswith(("http://", "https://")):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(body.webhook_url, json=draft.crm_payload)
                delivered_status = resp.status_code
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Webhook delivery failed: {exc}") from exc

    lead.crm_synced = True
    lead.crm_synced_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "status": "synced",
        "lead_id": lead.id,
        "webhook_status": delivered_status,
        "payload": draft.crm_payload,
    }


@router.delete("")
def clear_all_leads(db: Session = Depends(get_db)):
    """Reset the local lead database and domain cache."""
    deleted = db.query(Lead).delete()
    db.commit()
    domain_cache.clear()
    return {"deleted": deleted}
