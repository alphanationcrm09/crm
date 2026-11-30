#!/usr/bin/env python3
"""Loopback-only authenticated bridge between the private dashboard and local Ollama."""
from __future__ import annotations
import argparse
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from model_client import build_plan, check_model
from agent_runtime import list_agents, AGENTS

ALLOWED_ORIGIN = "https://alpha-nation-ai-hq.aalphanation.workers.dev"
MAX_BODY = 12000

class Handler(BaseHTTPRequestHandler):
    server_version = "AlphaNationLocalBridge/1.0"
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
        # Support browsers that require an explicit Private Network Access grant.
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
            elif self.path == "/agents":
                self._json(200, {"agents": list_agents(), "execution_enabled": False})
            else:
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
    args = parser.parse_args()
    if not args.token or len(args.token) < 32:
        parser.error("Provide a 32+ character token using --token or ALPHA_HQ_BRIDGE_TOKEN.")
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.daemon_threads = True
    server.token = args.token
    print("Alpha Nation local AI bridge listening on 127.0.0.1:8765")
    print("Allowed dashboard origin:", ALLOWED_ORIGIN)
    print("Press Ctrl+C to stop. Keep this window open while using local AI.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\\nStopping local bridge.")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
