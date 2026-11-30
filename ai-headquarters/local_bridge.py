#!/usr/bin/env python3
"""Loopback-only authenticated bridge for Alpha Nation local automation and Ollama."""
from __future__ import annotations

import argparse
import hmac
import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from model_client import build_plan, check_model
from agent_runtime import list_agents, AGENTS

ALLOWED_ORIGIN = "https://alpha-nation-ai-hq.aalphanation.workers.dev"
MAX_BODY = 12000
DATA = Path(__file__).resolve().parent / "data"

def _read_json(path: Path, default):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value
    except FileNotFoundError:
        return default
    except (OSError, json.JSONDecodeError):
        return None

def _tail_jsonl(path: Path, limit: int = 100):
    if not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()[-limit:]
        rows = []
        for line in lines:
            try:
                value = json.loads(line)
                if isinstance(value, dict):
                    rows.append(value)
            except json.JSONDecodeError:
                continue
        return rows
    except OSError:
        return []

def _fresh_status(status):
    if not isinstance(status, dict) or status.get("service") != "alpha-nation-local-automation":
        return False
    try:
        updated = datetime.fromisoformat(status.get("updated_at", ""))
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - updated).total_seconds() <= 180
    except (TypeError, ValueError):
        return False

class Handler(BaseHTTPRequestHandler):
    server_version = "AlphaNationLocalBridge/1.1"

    def log_message(self, fmt, *args):
        return

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", ALLOWED_ORIGIN)
        self.send_header("Vary", "Origin")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        origin = self.headers.get("Origin", "")
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + self.server.token
        if origin != ALLOWED_ORIGIN:
            self._json(403, {"error": "Origin is not authorized."})
            return False
        if not hmac.compare_digest(supplied, expected):
            self._json(401, {"error": "Invalid local bridge token."})
            return False
        return True

    def do_OPTIONS(self):
        if self.headers.get("Origin", "") != ALLOWED_ORIGIN:
            self._json(403, {"error": "Origin is not authorized."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", ALLOWED_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        if self.headers.get("Access-Control-Request-Private-Network", "").lower() == "true":
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "300")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def do_GET(self):
        if not self._authorized():
            return
        try:
            if self.path == "/health":
                self._json(200, check_model())
                return
            if self.path == "/agents":
                self._json(200, {"agents": list_agents(), "execution_enabled": False})
                return
            if self.path == "/status":
                model = check_model()
                status = _read_json(DATA / "automation_status.json", {})
                fresh = _fresh_status(status)
                self._json(200, {
                    "model": model,
                    "agents_registered": len(AGENTS),
                    "automation": {
                        "active": fresh,
                        "last_heartbeat": status.get("updated_at") if isinstance(status, dict) else None,
                        "running_job": status.get("running_job") if fresh else None,
                        "last_success": status.get("last_success", {}) if fresh else {},
                        "execution_limits": status.get("execution_limits", {}) if fresh else {},
                    },
                })
                return
            if self.path == "/activity":
                rows = _tail_jsonl(DATA / "automation_activity.jsonl", 100)
                self._json(200, {"activity": list(reversed(rows)), "source": "local_automation_activity"})
                return
            if self.path == "/tasks":
                rows = _read_json(DATA / "tasks.json", [])
                if not isinstance(rows, list):
                    self._json(503, {"error": "Local task register is unreadable."})
                    return
                safe_rows = []
                for item in rows[-200:]:
                    if not isinstance(item, dict):
                        continue
                    safe_rows.append({
                        "id": str(item.get("id", ""))[:80],
                        "description": str(item.get("description", ""))[:240],
                        "department": str(item.get("department", ""))[:40],
                        "status": str(item.get("status", ""))[:40],
                        "risk": str(item.get("risk", ""))[:40],
                        "created_at": str(item.get("created_at", ""))[:64],
                        "updated_at": str(item.get("updated_at", ""))[:64],
                        "execution_enabled": item.get("execution_enabled") is True,
                    })
                self._json(200, {"tasks": safe_rows, "source": "local_task_register"})
                return
            if self.path == "/reports/seo":
                report = _read_json(DATA / "reports" / "seo-audit-latest.json", {})
                if report is None:
                    self._json(503, {"error": "SEO report is unreadable."})
                    return
                self._json(200, {
                    "available": bool(report),
                    "report_type": report.get("report_type") if isinstance(report, dict) else None,
                    "generated_at": report.get("generated_at") if isinstance(report, dict) else None,
                    "site": report.get("site") if isinstance(report, dict) else None,
                    "scope": report.get("scope") if isinstance(report, dict) else None,
                    "summary": report.get("summary") if isinstance(report, dict) else None,
                    "findings": (report.get("findings") or [])[:40] if isinstance(report, dict) else [],
                })
                return
            if self.path == "/reports/daily":
                reports = sorted((DATA / "reports").glob("daily-owner-report-*.json"), reverse=True) if (DATA / "reports").exists() else []
                report = _read_json(reports[0], {}) if reports else {}
                if report is None:
                    self._json(503, {"error": "Daily report is unreadable."})
                    return
                self._json(200, {"available": bool(report), "report": report})
                return
            self._json(404, {"error": "Endpoint not found."})
        except Exception as exc:
            self._json(503, {"error": str(exc)[:240]})

    def do_POST(self):
        if not self._authorized():
            return
        if self.path != "/plan":
            self._json(404, {"error": "Endpoint not found."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 1 or size > MAX_BODY:
                self._json(413, {"error": "Request body size is invalid."})
                return
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict) or set(payload) != {"agent", "request"}:
                self._json(400, {"error": "Expected agent and request fields only."})
                return
            agent = payload["agent"]
            request = payload["request"]
            if not isinstance(agent, str) or agent not in AGENTS:
                self._json(400, {"error": "Unknown department role."})
                return
            if not isinstance(request, str) or not request.strip() or len(request) > 1600:
                self._json(400, {"error": "Request must contain 1 to 1600 characters."})
                return
            self._json(200, build_plan(request, department=AGENTS[agent]["department"]))
        except (ValueError, json.JSONDecodeError):
            self._json(400, {"error": "Invalid JSON request."})
        except Exception as exc:
            self._json(503, {"error": str(exc)[:240]})

def main():
    parser = argparse.ArgumentParser(description="Start the private Alpha Nation local AI bridge")
    parser.add_argument("--token", default=os.environ.get("ALPHA_HQ_BRIDGE_TOKEN"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("ALPHA_HQ_BRIDGE_PORT", "8765")))
    args = parser.parse_args()
    if not args.token or len(args.token) < 32:
        parser.error("Provide a 32+ character token using --token or ALPHA_HQ_BRIDGE_TOKEN.")
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535.")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    server.token = args.token
    print(f"Alpha Nation local AI bridge listening on 127.0.0.1:{args.port}")
    print("Allowed dashboard origin:", ALLOWED_ORIGIN)
    print("Press Ctrl+C to stop. Keep this process open while using local AI.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local bridge.")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()