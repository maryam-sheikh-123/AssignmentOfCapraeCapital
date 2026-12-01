"""Unit and integration tests for deduplication, signal parsing, ethics/DNS checks, scoring, and API."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.schemas import ScoringWeights
from app.services.dedup import clean_field, deduplicate_rows, extract_domain, parse_revenue_millions
from app.services.enrichment import (
    _parse_robots_allowed,
    classify_email_type,
    derive_transformation_signals,
    find_contact_subpages,
    parse_html_signals,
)
from app.services.scoring import score_lead


def _make_test_client(tmp_path):
    db_path = tmp_path / "test_dealscout.db"
    test_engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_placeholder_cleanup_and_domain_normalization():
    assert clean_field("Email information missing.") is None
    assert clean_field("Phone number unavailable.") is None
    assert clean_field("N/A") is None
    assert clean_field("ricky@ualett.com") == "ricky@ualett.com"
    assert extract_domain("https://www.locustec.com/about") == "locustec.com"
    assert extract_domain("http://ualett.com") == "ualett.com"
    assert parse_revenue_millions("$18.5M") == 18.5
    assert parse_revenue_millions("$8.0B") == 8000.0


def test_deduplicate_collapses_domain_and_name_duplicates():
    raw_rows = [
        {
            "Company": "Locus Technologies",
            "Website": "https://locustec.com",
            "Owner Email": "Email information missing.",
            "Revenue": "$18.5M",
            "Source": "Growjo",
        },
        {
            "Company": "Locus Technologies Inc.",
            "Website": "http://www.locustec.com/",
            "Owner Email": "info@locustec.com",
            "Revenue": "Financial data is currently unavailable.",
            "Source": "Apollo",
        },
        {
            "Company": "Locus Technologies",
            "Website": "",
            "Owner Email": "Email information missing.",
            "City": "Mountain View",
            "Source": "Growjo",
        },
    ]

    unique, merged = deduplicate_rows(raw_rows)
    assert len(unique) == 1
    assert merged == 2
    assert unique[0]["owner_email"] == "info@locustec.com"
    assert unique[0]["revenue_millions"] == 18.5
    assert unique[0]["city"] == "Mountain View"
    assert unique[0]["sources"] == "Growjo + Apollo"
    assert unique[0]["merged_count"] == 3


def test_html_signal_extraction_subpages_and_upside():
    html = """
    <html>
      <head>
        <title>Acme Industrial Co.</title>
        <meta name="viewport" content="width=device-width, initial-scale=1"/>
        <meta name="description" content="Legacy tools"/>
      </head>
      <body>
        <a href="/contact-us">Contact Us</a>
        <a href="/about">About</a>
        <a href="https://external.com/contact">External</a>
        <a href="mailto:sales@acmeindustrial.com">Contact</a>
        <a href="/careers">We're Hiring!</a>
        <a href="https://linkedin.com/company/acme-industrial">LinkedIn</a>
        <footer>Copyright 2021 Acme Industrial (412) 555-0199</footer>
      </body>
    </html>
    """
    parsed = parse_html_signals(html, "acmeindustrial.com")
    assert parsed["scraped_title"] == "Acme Industrial Co."
    assert parsed["mobile_friendly"] is True
    assert parsed["scraped_emails"] == ["sales@acmeindustrial.com"]
    assert parsed["has_careers_page"] is True
    assert parsed["copyright_year"] == 2021
    assert parsed["has_analytics"] is False

    subpages = find_contact_subpages(html, "https://acmeindustrial.com", "acmeindustrial.com")
    assert subpages == ["https://acmeindustrial.com/contact-us", "https://acmeindustrial.com/about"]

    upside, tags = derive_transformation_signals(
        {
            "verification_status": "verified",
            "ssl_valid": True,
            "robots_allowed": True,
            "mx_valid": True,
            "spf_valid": True,
            "dmarc_valid": True,
            "mail_provider": "Google Workspace",
            **parsed,
        },
        year_founded=1998,
    )
    assert upside == "high"
    assert "High Digital/AI Upside" in tags
    assert "SPF + DMARC Protected" in tags
    assert "robots.txt Respected" in tags


def test_email_classification_and_robots_compliance():
    assert classify_email_type("ricky@ualett.com") == "direct"
    assert classify_email_type("info@bookminders.com") == "role"
    assert classify_email_type("invalid") == "none"

    parser = _parse_robots_allowed("User-agent: *\nDisallow: /")
    assert parser.can_fetch("SaaSquatchSmartVerify", "https://example.com/") is False

    allow_parser = _parse_robots_allowed("User-agent: *\nAllow: /")
    assert allow_parser.can_fetch("SaaSquatchSmartVerify", "https://example.com/contact") is True


def test_scoring_deprioritizes_unreachable_and_honors_weights():
    healthy = score_lead(
        {
            "verification_status": "verified",
            "ssl_valid": True,
            "mx_valid": True,
            "spf_valid": True,
            "dmarc_valid": True,
            "mail_provider": "Microsoft 365",
            "email_syntax_valid": True,
            "email_type": "direct",
            "business_type": "B2B",
            "employees_count": 75,
            "revenue_millions": 12.0,
            "transformation_upside": "high",
            "year_founded": 2001,
            "owner_name": "Jane Doe",
            "owner_email": "jane@example.com",
            "has_careers_page": True,
        },
        ScoringWeights(),
    )
    dead = score_lead({"verification_status": "unreachable", "business_type": "B2B"}, ScoringWeights())
    assert healthy["score"] >= 80
    assert healthy["tier"] == "A"
    assert dead["score"] <= 35
    assert dead["tier"] == "C"


def test_api_sample_import_rescore_outreach_and_export(tmp_path):
    client = _make_test_client(tmp_path)

    res = client.post("/api/leads/import-sample")
    assert res.status_code == 200
    summary = res.json()
    assert summary["raw_rows"] == 16
    assert summary["unique_leads_after_dedup"] == 12
    assert summary["duplicates_merged"] == 4

    leads = client.get("/api/leads").json()
    assert len(leads) == 12
    assert "email_type" in leads[0]
    assert "spf_valid" in leads[0]

    rescore = client.post(
        "/api/leads/rescore",
        json={"verification": 10, "icp_fit": 60, "transformation_upside": 20, "growth_contact": 10},
    )
    assert rescore.status_code == 200

    first_id = leads[0]["id"]
    outreach = client.get(f"/api/leads/{first_id}/outreach")
    assert outreach.status_code == 200
    assert "email_subject" in outreach.json()

    export = client.get("/api/leads/export")
    assert export.status_code == 200
    assert "SPF Valid,DMARC Valid,Mail Provider,Mobile Ready,Robots Allowed,Email Type" in export.text
    app.dependency_overrides.clear()
