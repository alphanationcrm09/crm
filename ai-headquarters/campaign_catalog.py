"""Canonical campaign catalogue and conservative intake rules for Alpha Nation.

This catalogue distinguishes insurance products from non-insurance campaigns.
It is not a coverage, eligibility, licensing, or legal determination engine.
"""
from __future__ import annotations

CAMPAIGNS = {
    "life_insurance": {"label": "Life Insurance", "category": "insurance", "topics": ["How to compare term and permanent life insurance", "Questions to ask before choosing a life insurance policy"]},
    "final_expense": {"label": "Final Expense", "category": "insurance", "topics": ["What final expense insurance is designed to help with", "Questions families can ask about burial insurance"]},
    "home_insurance": {"label": "Home Insurance", "category": "insurance", "topics": ["Homeowners coverage terms to understand", "How deductibles and exclusions affect a homeowners policy"]},
    "mortgage_protection": {"label": "Mortgage Protection", "category": "insurance", "topics": ["How mortgage protection life insurance is commonly structured", "Questions to compare before considering mortgage protection"]},
    "term_life": {"label": "Term Life Insurance", "category": "insurance", "topics": ["How term life policy periods work", "What to compare when reviewing term life coverage"]},
    "whole_life": {"label": "Whole Life Insurance", "category": "insurance", "topics": ["How whole life premiums and cash value are described", "Questions to ask about whole life policy guarantees and values"]},
    "auto_insurance": {"label": "Auto Insurance", "category": "insurance", "topics": ["Understanding common auto insurance coverage terms", "What to review when comparing auto insurance options"]},
    "aca_health": {"label": "ACA Health Insurance", "category": "insurance", "topics": ["Understanding Marketplace plan metal levels and networks", "Questions to prepare before reviewing Marketplace health coverage"]},
    "medicare": {"label": "Medicare", "category": "insurance", "topics": ["Understanding the main parts of Medicare", "Questions to ask before comparing Medicare coverage options"]},
    "solar": {"label": "Solar", "category": "home_services", "topics": ["Questions homeowners can ask before evaluating a solar proposal", "Understanding solar proposal costs, warranties, and assumptions"]},
    "debt_settlement": {"label": "Debt Settlement", "category": "financial_services", "topics": ["Questions to ask before considering a debt settlement company", "Understanding fees, risks, and alternatives in debt settlement"]},
}

def campaign_options():
    return [{"id": key, **value} for key, value in CAMPAIGNS.items()]

def find_campaign(value: str):
    normalized = " ".join((value or "").casefold().replace("-", " ").split())
    aliases = {
        "aca": "aca_health", "health insurance": "aca_health", "aca health insurance": "aca_health",
        "final expense insurance": "final_expense", "burial insurance": "final_expense",
        "mortgage protection insurance": "mortgage_protection",
        "term life": "term_life", "whole life": "whole_life",
        "debt relief": "debt_settlement", "debt settlement": "debt_settlement",
        "homeowners insurance": "home_insurance", "auto": "auto_insurance",
    }
    if normalized in aliases:
        return aliases[normalized]
    for key, item in CAMPAIGNS.items():
        if normalized == item["label"].casefold():
            return key
    return None

def qualify_inquiry(payload: dict):
    """Check intake completeness and consent; never decide product eligibility or agent licensing."""
    if not isinstance(payload, dict):
        return {"intake_complete": False, "qualified": False, "handoff_ready": False, "reason": "invalid_payload"}
    campaign = find_campaign(str(payload.get("campaign") or payload.get("inquiry_type") or ""))
    name = str(payload.get("full_name") or payload.get("customer_name") or "").strip()
    phone = str(payload.get("phone") or "").strip()
    state = str(payload.get("state") or payload.get("state_code") or "").strip().upper()
    contact_consent = payload.get("contact_consent") is True
    referral_consent = payload.get("referral_consent") is True
    valid_phone = sum(ch.isdigit() for ch in phone) >= 7 and len(phone) <= 32
    valid_state = len(state) == 2 and state.isalpha()
    sensitive_review = campaign in {"aca_health", "medicare", "solar", "debt_settlement"}
    checks = {
        "campaign_recognized": campaign is not None,
        "name_present": 2 <= len(name) <= 120,
        "phone_valid": valid_phone,
        "state_code_present": valid_state,
        "contact_consent_recorded": contact_consent,
        "referral_consent_recorded": referral_consent,
        "specialist_review_not_required": not sensitive_review,
    }
    intake_checks = ["campaign_recognized", "name_present", "phone_valid", "state_code_present", "contact_consent_recorded"]
    intake_complete = all(checks[key] for key in intake_checks)
    handoff_ready = intake_complete and referral_consent and not sensitive_review and payload.get("licensed_agent_verified") is True
    status = "handoff_ready" if handoff_ready else ("needs_human_review" if intake_complete else "incomplete")
    return {
        "intake_complete": intake_complete,
        "qualified": False,
        "handoff_ready": handoff_ready,
        "status": status,
        "campaign_id": campaign,
        "checks": checks,
        "qualification_scope": "intake_completeness_only_not_insurance_or_service_eligibility",
        "reason": None if handoff_ready else status,
    }