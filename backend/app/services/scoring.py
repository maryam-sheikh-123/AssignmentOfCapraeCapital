"""Transparent, weight-driven ICP & acquisition-readiness scoring engine."""

from typing import Any

from app.schemas import ScoringWeights


def score_lead(lead_data: dict[str, Any], weights: ScoringWeights | None = None) -> dict[str, Any]:
    """Compute a 0-100 score, tier (A/B/C), pillar breakdown, and human-readable reasons."""
    w = weights or ScoringWeights()
    total_w = w.verification + w.icp_fit + w.transformation_upside + w.growth_contact
    if total_w <= 0:
        w = ScoringWeights()
        total_w = 100

    # 1. Verification & Deliverability (0-100 subscore)
    ver_pts = 0
    reasons: list[str] = []
    v_status = lead_data.get("verification_status", "pending")
    if v_status == "verified":
        ver_pts += 40
    elif v_status == "protected":
        ver_pts += 28
    if lead_data.get("ssl_valid"):
        ver_pts += 10
    if lead_data.get("mx_valid"):
        ver_pts += 25
        reasons.append(f"Email domain verified ({lead_data.get('mail_provider') or 'MX active'})")
        if lead_data.get("spf_valid") and lead_data.get("dmarc_valid"):
            ver_pts += 10
            reasons.append("SPF + DMARC configured (low bounce/spoof risk)")
    if lead_data.get("email_syntax_valid") or lead_data.get("scraped_emails"):
        ver_pts += 15
    ver_pts = min(100, ver_pts)

    # 2. ICP / Firmographic Fit (0-100 subscore)
    icp_pts = 0
    btype = (lead_data.get("business_type") or "").upper()
    if "B2B" in btype:
        icp_pts += 35
        reasons.append("B2B target profile")
    elif btype:
        icp_pts += 15

    emp = lead_data.get("employees_count") or 0
    if 20 <= emp <= 500:
        icp_pts += 35
        reasons.append(f"Ideal SMB/lower-mid-market scale ({emp} employees)")
    elif emp > 0:
        icp_pts += 18

    rev = lead_data.get("revenue_millions") or 0.0
    if 3.0 <= rev <= 150.0:
        icp_pts += 30
        reasons.append(f"Sweet-spot revenue (${rev:g}M)")
    elif rev > 0:
        icp_pts += 15
    icp_pts = min(100, icp_pts)

    # 3. Digital / AI Transformation Upside (0-100 subscore)
    upside = lead_data.get("transformation_upside", "unknown")
    if upside == "high":
        trans_pts = 95
        reasons.append("High digital/AI modernization upside")
    elif upside == "medium":
        trans_pts = 65
        reasons.append("Moderate digital modernization opportunity")
    elif upside == "low":
        trans_pts = 35
    else:
        trans_pts = 20

    founded = lead_data.get("year_founded")
    if founded and founded <= 2012 and trans_pts < 100:
        trans_pts = min(100, trans_pts + 10)

    # 4. Growth & Decision-Maker Contactability (0-100 subscore)
    growth_pts = 0
    if lead_data.get("owner_name"):
        growth_pts += 30
    email_type = lead_data.get("email_type")
    if email_type == "direct":
        growth_pts += 30
        reasons.append("Direct decision-maker email (not a shared inbox)")
    elif lead_data.get("owner_email") or lead_data.get("scraped_emails"):
        growth_pts += 18
        reasons.append("Only a shared role inbox (info@/sales@) found")
    if lead_data.get("company_phone") or lead_data.get("scraped_phones"):
        growth_pts += 15
    if lead_data.get("has_careers_page"):
        growth_pts += 15
        reasons.append("Active hiring detected on website")
    if lead_data.get("linkedin_url"):
        growth_pts += 10
    growth_pts = min(100, growth_pts)

    weighted_score = round(
        (
            ver_pts * w.verification
            + icp_pts * w.icp_fit
            + trans_pts * w.transformation_upside
            + growth_pts * w.growth_contact
        )
        / total_w
    )

    if v_status == "unreachable":
        weighted_score = min(weighted_score, 35)
        reasons.insert(0, "Domain unreachable — deprioritized to save outreach effort")

    tier = "A" if weighted_score >= 75 else ("B" if weighted_score >= 52 else "C")

    return {
        "score": weighted_score,
        "tier": tier,
        "breakdown": {
            "verification": ver_pts,
            "icp_fit": icp_pts,
            "transformation_upside": trans_pts,
            "growth_contact": growth_pts,
        },
        "reasons": reasons[:5],
    }
