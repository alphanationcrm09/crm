#!/usr/bin/env python3
"""Scheduled local automation for Alpha Nation AI HQ.

Initial jobs are read-only technical SEO checks, website availability checks,
local content drafting, and factual daily reporting. This service does not
publish content, contact customers, spend money, or write to CRM/website data.
"""
from __future__ import annotations

import argparse
import json
import signal
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from campaign_catalog import CAMPAIGNS
from department_manager import daily_report
from seo_auditor import run_audit, DEFAULT_SITE
from model_client import check_model, ModelUnavailable

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
STATE_FILE = DATA / "automation_state.json"
STATUS_FILE = DATA / "automation_status.json"
ACTIVITY_FILE = DATA / "automation_activity.jsonl"
REPORT_DIR = DATA / "reports"
STOP = False
CAMPAIGN_ORDER = list(CAMPAIGNS)

def utc_now():
    return datetime.now(timezone.utc)

def iso_now():
    return utc_now().isoformat(timespec="seconds")

def load_state():
    if not STATE_FILE.exists():
        return {"last_success": {}, "campaign_cursor": 0}
    try:
        value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            value.setdefault("last_success", {})
            value.setdefault("campaign_cursor", 0)
            return value
    except (OSError, json.JSONDecodeError):
        pass
    raise RuntimeError("Automation state is unreadable; refusing to reset it.")

def save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)

def event(kind: str, department: str, summary: str, details: dict | None = None):
    DATA.mkdir(parents=True, exist_ok=True)
    row = {"at": iso_now(), "event": kind, "department": department, "summary": summary, "details": details or {}}
    with ACTIVITY_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")

def website_health():
    req = Request(DEFAULT_SITE, headers={"User-Agent": "AlphaNationHQHealth/1.0"})
    started = time.monotonic()
    try:
        with urlopen(req, timeout=8) as response:
            status = response.status
            elapsed = round((time.monotonic() - started) * 1000)
    except HTTPError as exc:
        status, elapsed = exc.code, round((time.monotonic() - started) * 1000)
    except (URLError, TimeoutError, OSError):
        status, elapsed = None, round((time.monotonic() - started) * 1000)
    return {"url": DEFAULT_SITE, "http_status": status, "elapsed_ms": elapsed, "healthy": status == 200}

def write_daily_report():
    report = daily_report()
    report["generated_at_utc"] = iso_now()
    report["source"] = "local_task_register_and_automation_activity"
    report["website_health"] = website_health()
    report["seo_report_file"] = str(REPORT_DIR / "seo-audit-latest.json") if (REPORT_DIR / "seo-audit-latest.json").exists() else None
    report["automation"] = {
        "content_drafts_unpublished": len(list((DATA / "content" / "drafts").glob("*.json"))) if (DATA / "content" / "drafts").exists() else 0,
        "customer_messages_sent": 0,
        "crm_writes": 0,
        "website_publications": 0,
        "paid_spend": 0,
    }
    stamp = utc_now().strftime("%Y%m%d")
    path = REPORT_DIR / f"daily-owner-report-{stamp}.json"
    save_json(path, report)
    event("report_generated", "ceo", "Daily factual owner report generated.", {"report_file": str(path)})
    return str(path)

def run_job(name: str):
    if name == "website_health":
        data = website_health()
        event("health_check_completed" if data["healthy"] else "health_check_failed", "technology", "Website availability check completed.", data)
        return data
    if name == "seo_audit":
        report = run_audit(max_pages=40)
        event("seo_audit_completed", "marketing", "Read-only technical SEO audit completed.", {
            "pages_checked": report["scope"]["pages_checked"],
            "pages_returning_200": report["summary"]["pages_returning_200"],
            "finding_count": report["summary"]["finding_count"],
            "report_file": str(REPORT_DIR / "seo-audit-latest.json"),
        })
        return report["summary"]
    if name == "content_draft":
        from content_drafter import generate_draft
        state = load_state()
        cursor = int(state.get("campaign_cursor", 0)) % len(CAMPAIGN_ORDER)
        campaign = CAMPAIGN_ORDER[cursor]
        topics = CAMPAIGNS[campaign]["topics"]
        article = generate_draft(campaign, topics[(cursor // len(CAMPAIGN_ORDER)) % len(topics)])
        state["campaign_cursor"] = (cursor + 1) % len(CAMPAIGN_ORDER)
        save_json(STATE_FILE, state)
        event("content_draft_created", "marketing", "Educational content draft created; publication is disabled.", {
            "campaign": article["campaign"], "title": article["title"], "status": article["status"],
            "file": article["file"], "publish_enabled": False,
        })
        return {"campaign": article["campaign"], "title": article["title"], "status": article["status"]}
    if name == "daily_report":
        return {"report_file": write_daily_report()}
    if name == "local_model_health":
        try:
            data = check_model()
        except ModelUnavailable as exc:
            data = {"model_available": False, "reason": "model_unavailable"}
        event("local_model_checked", "technology", "Local AI runtime check completed.", {
            "model_available": bool(data.get("model_available")), "configured_model": data.get("configured_model"),
        })
        return data
    raise ValueError("Unknown automation job.")

SCHEDULE = {
    "website_health": timedelta(minutes=30),
    "seo_audit": timedelta(hours=6),
    "content_draft": timedelta(hours=24),
    "daily_report": timedelta(hours=24),
    "local_model_health": timedelta(minutes=10),
}

def update_status(state: dict, running: str | None = None):
    status = {
        "service": "alpha-nation-local-automation",
        "enabled": True,
        "running_job": running,
        "updated_at": iso_now(),
        "last_success": state.get("last_success", {}),
        "campaign_rotation": CAMPAIGN_ORDER,
        "execution_limits": {
            "publications": False,
            "crm_writes": False,
            "customer_messages": False,
            "payments": False,
            "policy_changes": False,
            "paid_spend": False,
        },
    }
    save_json(STATUS_FILE, status)

def is_due(state: dict, name: str, now):
    last = state.get("last_success", {}).get(name)
    if not last:
        return True
    try:
        previous = datetime.fromisoformat(last)
        if previous.tzinfo is None:
            previous = previous.replace(tzinfo=timezone.utc)
        return now - previous >= SCHEDULE[name]
    except (ValueError, TypeError):
        return True

def run_once(force: bool = False):
    state = load_state()
    now = utc_now()
    update_status(state)
    outcomes = {}
    for name in SCHEDULE:
        if not force and not is_due(state, name, now):
            continue
        update_status(state, name)
        try:
            outcomes[name] = {"status": "completed", "result": run_job(name)}
            state["last_success"][name] = iso_now()
        except Exception as exc:
            outcomes[name] = {"status": "failed", "error": type(exc).__name__}
            event("automation_job_failed", "technology" if name in ("website_health", "local_model_health") else "marketing",
                  f"{name} did not complete; it will be retried on the next cycle.", {"error_type": type(exc).__name__})
        save_json(STATE_FILE, state)
        update_status(state)
    return outcomes

def _stop(_signum, _frame):
    global STOP
    STOP = True

def main():
    parser = argparse.ArgumentParser(description="Alpha Nation scheduled local automation daemon")
    parser.add_argument("--once", action="store_true", help="run any due scheduled jobs once and exit")
    parser.add_argument("--force", action="store_true", help="run all scheduled jobs once")
    parser.add_argument("--interval", type=int, default=60, help="scheduler check interval in seconds")
    args = parser.parse_args()
    if args.interval < 30 or args.interval > 3600:
        parser.error("--interval must be between 30 and 3600 seconds")
    signal.signal(signal.SIGINT, _stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _stop)
    DATA.mkdir(parents=True, exist_ok=True)
    event("automation_started", "ceo", "Automatic local scheduler started.", {"interval_seconds": args.interval})
    if args.once or args.force:
        print(json.dumps(run_once(force=args.force), indent=2, ensure_ascii=False))
        return
    while not STOP:
        try:
            state = load_state()
            update_status(state)
            outcomes = run_once()
            if outcomes:
                print(json.dumps({"at": iso_now(), "outcomes": outcomes}, ensure_ascii=False))
        except Exception as exc:
            event("scheduler_error", "technology", "Scheduler cycle failed; it will retry.", {"error_type": type(exc).__name__})
        for _ in range(args.interval):
            if STOP:
                break
            time.sleep(1)
    event("automation_stopped", "ceo", "Automatic local scheduler stopped.")

if __name__ == "__main__":
    main()