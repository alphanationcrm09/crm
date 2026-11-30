#!/usr/bin/env python3
"""Unattended local worker for approved, read-only Alpha Nation tasks.

The first scheduled task is a deterministic technical SEO audit. This process
never publishes content, changes the website, contacts consumers, spends money,
or writes to the CRM. It records real reports and retries after failures.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import threading
import time
from typing import Callable
from urllib.parse import urlparse

import seo_audit

DEFAULT_SITE_URL = "https://alpha-ins.aalphanation.workers.dev"
DEFAULT_INTERVAL_SECONDS = 300
AUDIT_INTERVAL = timedelta(hours=24)
FAILURE_RETRY_INTERVAL = timedelta(hours=1)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_time(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def default_root() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    return (Path(local_app_data) if local_app_data else Path.home() / ".local" / "share") / "AlphaNationAI"


def validate_site_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("SEO audit URL must be a public HTTPS origin.")
    if parsed.hostname.lower() not in {
        "alpha-ins.aalphanation.workers.dev",
        "www.alphanation.com",
        "alphanation.com",
    }:
        raise ValueError("SEO audit URL is not on the Alpha Nation website allowlist.")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("SEO audit URL must be an origin without a path, query or fragment.")
    return parsed.origin if hasattr(parsed, "origin") else f"{parsed.scheme}://{parsed.netloc}"


class LocalWorker:
    def __init__(
        self,
        root: Path | None = None,
        site_url: str = DEFAULT_SITE_URL,
        audit_fn: Callable[..., dict] = seo_audit.run_audit,
        report_fn: Callable[..., Path] = seo_audit.write_report,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.root = root or default_root()
        self.state_path = self.root / "worker-state.json"
        self.log_dir = self.root / "logs"
        self.report_dir = self.root / "reports" / "seo"
        self.site_url = validate_site_url(site_url)
        self.audit_fn = audit_fn
        self.report_fn = report_fn
        self.clock = clock
        self.logger = self._make_logger()

    def _make_logger(self) -> logging.Logger:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger("alpha_nation_local_worker")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        if not logger.handlers:
            handler = RotatingFileHandler(
                self.log_dir / "local-worker.log",
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8",
            )
            handler.setFormatter(logging.Formatter("%(asctime)sZ %(levelname)s %(message)s"))
            logger.addHandler(handler)
        return logger

    def close(self) -> None:
        for handler in list(self.logger.handlers):
            handler.flush()
            handler.close()
            self.logger.removeHandler(handler)

    def load_state(self) -> dict:
        if not self.state_path.exists():
            return {"version": 1, "last_success_at": None, "last_attempt_at": None, "last_error": None}
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError("Worker state is unreadable; refusing to overwrite it.") from exc
        if not isinstance(state, dict) or state.get("version") != 1:
            raise RuntimeError("Worker state has an unsupported format; refusing to overwrite it.")
        return state

    def save_state(self, state: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temporary.replace(self.state_path)

    def is_due(self, now: datetime | None = None) -> bool:
        current = (now or self.clock()).astimezone(timezone.utc)
        state = self.load_state()
        last_success = parse_time(state.get("last_success_at"))
        if last_success is not None:
            return current - last_success >= AUDIT_INTERVAL
        last_attempt = parse_time(state.get("last_attempt_at"))
        if last_attempt is not None:
            return current - last_attempt >= FAILURE_RETRY_INTERVAL
        return True

    def run_once(self, force: bool = False) -> dict:
        now = self.clock().astimezone(timezone.utc)
        state = self.load_state()
        if not force and not self.is_due(now):
            return {"status": "not_due", "next_check_seconds": DEFAULT_INTERVAL_SECONDS}

        state["last_attempt_at"] = iso(now)
        state["last_error"] = None
        self.save_state(state)
        try:
            report = self.audit_fn(self.site_url, max_pages=80, timeout=15)
            report_path = self.report_fn(report, self.report_dir)
            completed_at = self.clock().astimezone(timezone.utc)
            state["last_success_at"] = iso(completed_at)
            state["last_report_path"] = str(report_path)
            state["last_report_page_count"] = int(report.get("pages_crawled", 0))
            state["last_report_issue_count"] = int(report.get("issue_count", 0))
            state["last_error"] = None
            self.save_state(state)
            self.logger.info(
                "seo_audit_completed pages=%s issues=%s",
                state["last_report_page_count"],
                state["last_report_issue_count"],
            )
            return {
                "status": "completed",
                "report_path": str(report_path),
                "pages_crawled": state["last_report_page_count"],
                "issue_count": state["last_report_issue_count"],
            }
        except Exception as exc:
            # Do not persist exception text: external responses can contain untrusted content.
            state["last_error"] = type(exc).__name__
            self.save_state(state)
            self.logger.error("seo_audit_failed error_type=%s", type(exc).__name__)
            return {"status": "failed", "error_type": type(exc).__name__}

    def run_forever(self, interval_seconds: int = DEFAULT_INTERVAL_SECONDS, stop_event: threading.Event | None = None) -> None:
        if not 60 <= interval_seconds <= 3600:
            raise ValueError("Worker interval must be between 60 and 3600 seconds.")
        stop = stop_event or threading.Event()
        self.logger.info("worker_started interval_seconds=%s site=%s", interval_seconds, self.site_url)
        while not stop.is_set():
            try:
                result = self.run_once()
                if result["status"] != "not_due":
                    self.logger.info("worker_cycle status=%s", result["status"])
            except Exception as exc:
                self.logger.error("worker_cycle_failed error_type=%s", type(exc).__name__)
            stop.wait(interval_seconds)


def main() -> int:
    parser = argparse.ArgumentParser(description="Alpha Nation unattended local SEO worker.")
    parser.add_argument("--site-url", default=os.environ.get("ALPHA_HQ_SEO_SITE_URL", DEFAULT_SITE_URL))
    parser.add_argument("--interval-seconds", type=int, default=DEFAULT_INTERVAL_SECONDS)
    parser.add_argument("--once", action="store_true", help="Run only if an audit is due, then exit.")
    parser.add_argument("--force", action="store_true", help="Run one audit even if the daily interval has not elapsed.")
    args = parser.parse_args()
    try:
        worker = LocalWorker(site_url=args.site_url)
        if args.once or args.force:
            try:
                result = worker.run_once(force=args.force)
                print(json.dumps(result, ensure_ascii=False))
                return 0 if result["status"] in ("completed", "not_due") else 2
            finally:
                worker.close()
        try:
            worker.run_forever(args.interval_seconds)
        finally:
            worker.close()
        return 0
    except KeyboardInterrupt:
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print("Local worker could not start: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
