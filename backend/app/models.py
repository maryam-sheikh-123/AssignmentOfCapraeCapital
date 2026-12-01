"""SQLAlchemy ORM models for leads, enrichment audits, and CRM sync logs."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text

from app.database import Base


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class Lead(Base):
    """Deduplicated company lead enriched with live verification and scoring data."""

    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    normalized_name = Column(String(255), nullable=False, index=True)
    website = Column(String(512), nullable=True)
    domain = Column(String(255), nullable=True, unique=True, index=True)
    industry = Column(String(255), nullable=True, index=True)
    product_category = Column(Text, nullable=True)
    business_type = Column(String(64), nullable=True)
    employees_count = Column(Integer, nullable=True)
    revenue_text = Column(String(128), nullable=True)
    revenue_millions = Column(Float, nullable=True)
    year_founded = Column(Integer, nullable=True)
    bbb_rating = Column(String(32), nullable=True)
    city = Column(String(128), nullable=True)
    state = Column(String(64), nullable=True)
    company_phone = Column(String(128), nullable=True)
    owner_name = Column(String(255), nullable=True)
    owner_title = Column(String(255), nullable=True)
    owner_email = Column(String(255), nullable=True)
    sources = Column(String(255), nullable=True)
    merged_count = Column(Integer, default=1, nullable=False)
    merged_aliases_json = Column(Text, default="[]", nullable=False)

    # Live Verification & Scraping Audit fields
    verification_status = Column(String(32), default="pending", nullable=False, index=True)
    http_status = Column(Integer, nullable=True)
    response_ms = Column(Integer, nullable=True)
    ssl_valid = Column(Boolean, default=False, nullable=False)
    mx_valid = Column(Boolean, default=False, nullable=False)
    mail_provider = Column(String(128), nullable=True)
    spf_valid = Column(Boolean, default=False, nullable=False)
    dmarc_valid = Column(Boolean, default=False, nullable=False)
    dmarc_policy = Column(String(16), nullable=True)
    email_syntax_valid = Column(Boolean, default=False, nullable=False)
    email_type = Column(String(16), default="none", nullable=False)
    robots_allowed = Column(Boolean, default=True, nullable=False)
    subpages_crawled = Column(Integer, default=0, nullable=False)
    mobile_friendly = Column(Boolean, default=False, nullable=False)
    scraped_title = Column(String(512), nullable=True)
    scraped_description = Column(Text, nullable=True)
    scraped_emails_json = Column(Text, default="[]", nullable=False)
    scraped_phones_json = Column(Text, default="[]", nullable=False)
    linkedin_url = Column(String(512), nullable=True)
    tech_stack_json = Column(Text, default="[]", nullable=False)
    copyright_year = Column(Integer, nullable=True)
    has_careers_page = Column(Boolean, default=False, nullable=False)
    has_analytics = Column(Boolean, default=False, nullable=False)
    transformation_upside = Column(String(32), default="unknown", nullable=False)
    signal_tags_json = Column(Text, default="[]", nullable=False)
    audit_error = Column(Text, nullable=True)
    last_verified_at = Column(DateTime, nullable=True)

    # Explainable Scoring fields
    score = Column(Integer, default=0, nullable=False, index=True)
    tier = Column(String(8), default="C", nullable=False, index=True)
    score_breakdown_json = Column(Text, default="{}", nullable=False)
    score_reasons_json = Column(Text, default="[]", nullable=False)

    # CRM Sync
    crm_synced = Column(Boolean, default=False, nullable=False)
    crm_synced_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
