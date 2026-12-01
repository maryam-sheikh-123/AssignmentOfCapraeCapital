"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class ScoringWeights(BaseModel):
    """User-adjustable ICP & Acquisition scoring weights (normalized automatically)."""

    verification: int = Field(default=30, ge=0, le=100)
    icp_fit: int = Field(default=25, ge=0, le=100)
    transformation_upside: int = Field(default=25, ge=0, le=100)
    growth_contact: int = Field(default=20, ge=0, le=100)


class LeadOut(BaseModel):
    """Serialized lead intelligence record."""

    id: int
    company_name: str
    website: str | None = None
    domain: str | None = None
    industry: str | None = None
    product_category: str | None = None
    business_type: str | None = None
    employees_count: int | None = None
    revenue_text: str | None = None
    revenue_millions: float | None = None
    year_founded: int | None = None
    bbb_rating: str | None = None
    city: str | None = None
    state: str | None = None
    company_phone: str | None = None
    owner_name: str | None = None
    owner_title: str | None = None
    owner_email: str | None = None
    sources: str | None = None
    merged_count: int
    merged_aliases: list[str]

    verification_status: str
    http_status: int | None = None
    response_ms: int | None = None
    ssl_valid: bool
    mx_valid: bool
    mail_provider: str | None = None
    spf_valid: bool
    dmarc_valid: bool
    dmarc_policy: str | None = None
    email_syntax_valid: bool
    email_type: str
    robots_allowed: bool
    subpages_crawled: int
    mobile_friendly: bool
    scraped_title: str | None = None
    scraped_description: str | None = None
    scraped_emails: list[str]
    scraped_phones: list[str]
    linkedin_url: str | None = None
    tech_stack: list[str]
    copyright_year: int | None = None
    has_careers_page: bool
    has_analytics: bool
    transformation_upside: str
    signal_tags: list[str]
    audit_error: str | None = None
    last_verified_at: datetime | None = None

    score: int
    tier: str
    score_breakdown: dict[str, Any]
    score_reasons: list[str]
    crm_synced: bool
    crm_synced_at: datetime | None = None


class ImportSummary(BaseModel):
    """Summary returned after ingesting and deduplicating raw leads."""

    raw_rows: int
    unique_leads_after_dedup: int
    duplicates_merged: int
    created_count: int
    updated_count: int


class AddDomainRequest(BaseModel):
    """Request to scrape, verify, and score a single live domain on demand."""

    domain_or_url: str = Field(..., min_length=3, max_length=255)
    company_name: str | None = None
    industry: str | None = None
    verify_immediately: bool = True


class DiscoverRequest(BaseModel):
    """Request to scrape live businesses by industry and location."""

    industry: str = Field(..., min_length=2, max_length=120)
    location: str = Field(..., min_length=2, max_length=120)
    limit: int = Field(default=10, ge=1, le=20)
    verify_immediately: bool = True


class DiscoverResult(BaseModel):
    """Outcome of a live business discovery scrape."""

    query: str
    discovered_count: int
    created_count: int
    duplicates_merged: int
    leads: list[LeadOut]


class EnrichRequest(BaseModel):
    """Batch live verification request."""

    lead_ids: list[int] | None = None
    force_refresh: bool = False


class EnrichResult(BaseModel):
    """Outcome of a batch live verification run."""

    processed: int
    verified_live: int
    unreachable: int
    cache_hits: int


class OutreachDraft(BaseModel):
    """Signal-driven outreach assets and CRM payload."""

    lead_id: int
    company_name: str
    email_subject: str
    email_body: str
    linkedin_note: str
    call_opener: str
    crm_payload: dict[str, Any]


class CrmSyncRequest(BaseModel):
    """Optional webhook URL for live CRM push."""

    webhook_url: str | None = None


class StatsOut(BaseModel):
    """Dashboard KPI metrics."""

    total_unique_leads: int
    total_raw_records: int
    duplicates_merged: int
    verified_count: int
    mx_verified_count: int
    direct_email_count: int
    unreachable_count: int
    pending_count: int
    high_priority_count: int
    high_upside_count: int
    avg_score: float
    cache_hits: int
    cache_misses: int
