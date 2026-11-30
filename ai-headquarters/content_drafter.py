#!/usr/bin/env python3
"""Generate local, unpublished educational content drafts for compliance review."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from campaign_catalog import CAMPAIGNS
from model_client import _post, _settings, ModelResponseError

BASE = Path(__file__).resolve().parent
DRAFT_DIR = BASE / "data" / "content" / "drafts"
BLOCKED_CLAIMS = (
    "guaranteed approval", "guaranteed coverage", "guaranteed savings",
    "everyone qualifies", "no one is turned down", "lowest price",
    "best rate in america", "save 50%", "instant approval",
    "no medical questions ever", "government endorsed",
)

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")[:72] or "article"

def validate_draft(data: dict, campaign_id: str):
    if campaign_id not in CAMPAIGNS:
        raise ValueError("Unknown campaign.")
    if not isinstance(data, dict):
        raise ModelResponseError("Content model did not return a JSON object.")
    title = data.get("title")
    description = data.get("meta_description")
    body = data.get("body_markdown")
    if not isinstance(title, str) or not 25 <= len(title.strip()) <= 80:
        raise ModelResponseError("Draft title must be 25–80 characters.")
    if not isinstance(description, str) or not 80 <= len(description.strip()) <= 170:
        raise ModelResponseError("Meta description must be 80–170 characters.")
    if not isinstance(body, str):
        raise ModelResponseError("Draft body is missing.")
    words = re.findall(r"\b[\w'-]+\b", body)
    if not 250 <= len(words) <= 1000:
        raise ModelResponseError("Educational draft must contain 250–1,000 words.")
    normalized = (title + " " + description + " " + body).casefold()
    hits = [claim for claim in BLOCKED_CLAIMS if claim in normalized]
    if hits:
        raise ModelResponseError("Draft contains a prohibited absolute or unsupported marketing claim.")
    faqs = data.get("faqs")
    if not isinstance(faqs, list) or not 3 <= len(faqs) <= 5:
        raise ModelResponseError("Draft must include three to five FAQs.")
    for faq in faqs:
        if not isinstance(faq, dict) or not all(isinstance(faq.get(k), str) and faq[k].strip() for k in ("question", "answer")):
            raise ModelResponseError("FAQ structure is invalid.")
    primary = data.get("primary_keyword")
    if not isinstance(primary, str) or not primary.strip() or len(primary) > 90:
        raise ModelResponseError("Primary search topic is missing.")
    return {
        "title": title.strip(),
        "meta_description": description.strip(),
        "primary_keyword": primary.strip(),
        "excerpt": str(data.get("excerpt") or "").strip()[:300],
        "body_markdown": body.strip(),
        "faqs": faqs,
        "campaign_id": campaign_id,
        "campaign": CAMPAIGNS[campaign_id]["label"],
        "status": "draft_requires_compliance_review",
        "publish_enabled": False,
        "compliance": {
            "automated_screen": "passed_basic_phrase_screen",
            "human_review_required": True,
            "licensed_review_required_for_product_specific_claims": True,
            "screen_scope": "basic_claim_phrase_screen_not_legal_or_regulatory_approval",
        },
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "local_ollama",
    }

def generate_draft(campaign_id: str, topic: str | None = None):
    if campaign_id not in CAMPAIGNS:
        raise ValueError("Unknown campaign.")
    item = CAMPAIGNS[campaign_id]
    topic = topic or item["topics"][0]
    host, model = _settings()
    system = (
        "You write cautious, educational US consumer information for Alpha Nation. "
        "Return only valid JSON with keys: title, meta_description, primary_keyword, excerpt, body_markdown, faqs. "
        "Write 250 to 1000 words and 3 to 5 FAQs. Use clear plain English, original wording, and helpful headings. "
        "Do not recommend or sell a specific policy, quote prices, name carriers, promise outcomes, assess eligibility, "
        "claim a reader is approved, describe a product as best, or provide legal, tax, medical, or financial advice. "
        "Do not invent state rules, enrollment dates, statistics, citations, testimonials, or source URLs. "
        "Explain that availability, eligibility, terms and rules vary and must be confirmed with the relevant licensed or qualified professional. "
        "For Medicare and ACA, do not compare plans or recommend enrollment; keep it to neutral educational orientation. "
        "For debt settlement, explain risks and alternatives neutrally and do not guarantee debt reduction. "
        "For solar, do not invent savings, utility rates, tax credits or payback periods. "
        "Avoid urgency pressure and fear tactics. Do not include personal-data collection requests in the article."
    )
    user = (
        f"Campaign: {item['label']} ({item['category']}).\n"
        f"Topic: {topic}.\n"
        "Create a search-friendly educational article draft with one H1 title, logical H2 headings, a concise meta description, "
        "one natural primary keyword, a short excerpt, and 3–5 factual FAQs. Include a brief note that readers should verify "
        "specific details with the appropriate licensed or qualified professional. Return JSON only."
    )
    result = _post("/api/chat", {
        "model": model,
        "stream": False,
        "format": "json",
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 1600, "top_p": 0.85},
    }, timeout=300)
    try:
        raw = json.loads(result["message"]["content"])
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ModelResponseError("Local model returned invalid article JSON.") from exc
    article = validate_draft(raw, campaign_id)
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    filename = _slug(article["title"]) + ".json"
    target = DRAFT_DIR / filename
    if target.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        target = DRAFT_DIR / (_slug(article["title"]) + "-" + stamp + ".json")
    target.write_text(json.dumps(article, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    article["file"] = str(target)
    return article

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Create a local educational content draft; never publish.")
    parser.add_argument("--campaign", required=True, choices=tuple(CAMPAIGNS))
    parser.add_argument("--topic")
    args = parser.parse_args()
    print(json.dumps(generate_draft(args.campaign, args.topic), indent=2, ensure_ascii=False))