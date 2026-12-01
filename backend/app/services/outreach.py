"""Signal-driven personalized outreach and CRM payload generator."""

import json
from typing import Any

from app.models import Lead
from app.schemas import OutreachDraft


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def build_outreach_draft(lead: Lead) -> OutreachDraft:
    """Generate tailored cold email, LinkedIn note, call opener, and CRM JSON from live signals."""
    first_name = (lead.owner_name or "").split()[0] if lead.owner_name else "there"
    company = lead.company_name
    industry = lead.industry or "your sector"
    tech_stack = _safe_json_list(lead.tech_stack_json)
    signals = _safe_json_list(lead.signal_tags_json)
    scraped_emails = _safe_json_list(lead.scraped_emails_json)

    if lead.transformation_upside == "high":
        angle = (
            f"I noticed {company} has built a strong reputation in {industry}"
            + (f" since {lead.year_founded}" if lead.year_founded else "")
            + ", while your current web presence still runs on a lighter/legacy setup without full modern analytics."
        )
        value_prop = "practical AI automation and modern customer acquisition workflows that unlock measurable growth without disrupting core operations"
    elif lead.has_careers_page:
        angle = f"I saw {company} is actively hiring on your site—congrats on the momentum in {industry}."
        value_prop = "automated B2B pipeline intelligence and operational AI workflows so your team scales faster without adding manual overhead"
    else:
        angle = (
            f"I reviewed {company}'s footprint in {industry}"
            + (f" ({', '.join(tech_stack[:2])})" if tech_stack else "")
            + " and saw strong alignment with the operators we partner with."
        )
        value_prop = "targeted B2B lead intelligence and AI-driven revenue workflows"

    email_subject = f"Quick question on {company}'s growth & AI roadmap"
    email_body = (
        f"Hi {first_name},\n\n"
        f"{angle}\n\n"
        f"At Caprae / SaaSquatch, we work with established {industry} operators on {value_prop}. "
        f"Given {company}'s position"
        + (f" ({lead.employees_count} team members)" if lead.employees_count else "")
        + ", I'd love to share two concrete ideas tailored to your current setup.\n\n"
        f"Open to a brief 10-minute chat this week?\n\n"
        f"Best,\n[Your Name]"
    )

    linkedin_note = (
        f"Hi {first_name} — came across {company} while researching standout {industry} businesses. "
        f"Would love to connect and swap notes on scaling operations with lightweight AI."
    )

    call_opener = (
        f"Hi {first_name}, calling briefly from Caprae — I was looking at {company}'s footprint in {industry} "
        f"and wanted to ask how you're currently prioritizing outbound pipeline and digital automation this quarter."
    )

    crm_payload: dict[str, Any] = {
        "external_id": f"dealscout-{lead.id}",
        "company": {
            "name": lead.company_name,
            "domain": lead.domain,
            "website": lead.website,
            "industry": lead.industry,
            "employees": lead.employees_count,
            "revenue_millions": lead.revenue_millions,
            "city": lead.city,
            "state": lead.state,
        },
        "contact": {
            "name": lead.owner_name,
            "title": lead.owner_title,
            "email": lead.owner_email or (scraped_emails[0] if scraped_emails else None),
            "phone": lead.company_phone,
            "linkedin_url": lead.linkedin_url,
        },
        "intelligence": {
            "score": lead.score,
            "tier": lead.tier,
            "verification_status": lead.verification_status,
            "mx_valid": lead.mx_valid,
            "mail_provider": lead.mail_provider,
            "transformation_upside": lead.transformation_upside,
            "signals": signals,
            "tech_stack": tech_stack,
        },
    }

    return OutreachDraft(
        lead_id=lead.id,
        company_name=company,
        email_subject=email_subject,
        email_body=email_body,
        linkedin_note=linkedin_note,
        call_opener=call_opener,
        crm_payload=crm_payload,
    )
