import importlib.util
import inspect
import json
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import model_client

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("alpha_local_bridge", ROOT / "local_bridge.py")
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

class LocalBridgeTests(unittest.TestCase):
    def test_server_binds_only_to_loopback(self):
        source = inspect.getsource(bridge.main)
        self.assertIn('ThreadingHTTPServer(("127.0.0.1", args.port)', source)
        self.assertIn('os.environ.get("ALPHA_HQ_BRIDGE_PORT", "8765")', source)

    def test_origin_and_token_are_both_required(self):
        handler = object.__new__(bridge.Handler)
        handler.headers = {"Origin": bridge.ALLOWED_ORIGIN, "Authorization": "Bearer " + "a" * 40}
        handler.server = MagicMock(token="a" * 40)
        handler._json = MagicMock()
        self.assertTrue(handler._authorized())
        handler.headers = {"Origin": "https://evil.example", "Authorization": "Bearer " + "a" * 40}
        self.assertFalse(handler._authorized())
        handler.headers = {"Origin": bridge.ALLOWED_ORIGIN, "Authorization": "Bearer wrong"}
        self.assertFalse(handler._authorized())


    def test_preflight_allows_local_network_access_for_dashboard_origin(self):
        handler = object.__new__(bridge.Handler)
        handler.headers = {
            "Origin": bridge.ALLOWED_ORIGIN,
            "Access-Control-Request-Private-Network": "true",
        }
        handler.send_response = MagicMock()
        handler.send_header = MagicMock()
        handler.end_headers = MagicMock()
        handler.do_OPTIONS()
        handler.send_response.assert_called_once_with(204)
        handler.send_header.assert_any_call("Access-Control-Allow-Private-Network", "true")

    def test_ollama_host_rejects_prefix_spoofing(self):
        with patch.dict(os.environ, {"ALPHA_OLLAMA_HOST": "http://127.0.0.1.attacker.example"}):
            with self.assertRaises(ValueError):
                model_client._settings()

    def test_ollama_host_accepts_loopback(self):
        with patch.dict(os.environ, {"ALPHA_OLLAMA_HOST": "http://127.0.0.1:11434"}):
            host, _ = model_client._settings()
            self.assertEqual(host, "http://127.0.0.1:11434")

    def test_windows_launcher_checks_and_protects_local_runtime(self):
        launcher = (ROOT / "Start-AlphaNationAI.ps1").read_text(encoding="utf-8")
        for required in (
            "http://127.0.0.1:11434/api/tags",
            "qwen2.5:3b",
            "secrets.token_urlsafe(32)",
            "WindowsIdentity",
            "icacls.exe",
            "local_bridge.py",
            "ALPHA_HQ_BRIDGE_TOKEN",
        ):
            self.assertIn(required, launcher)
        self.assertNotIn('--token $token', launcher)

    def test_selected_department_is_authoritative_over_model_label(self):
        content = {
            "title": "Compliance checklist",
            "summary": "A short internal compliance review checklist.",
            "department": "operations",
            "steps": ["Review approved disclosures."],
            "approvals": ["Owner review"],
        }
        wrong_department = {"message": {"content": json.dumps(content)}}
        corrected_content = {**content, "department": "compliance"}
        corrected_department = {"message": {"content": json.dumps(corrected_content)}}
        with patch.object(model_client, "_post", side_effect=[wrong_department, corrected_department]) as mocked:
            plan = model_client.build_plan("Prepare a compliance checklist.", department="compliance")
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(plan["department"], "compliance")
        self.assertFalse(plan["execution_enabled"])

    def test_incomplete_local_plan_is_retried_once(self):
        incomplete = {"message": {"content": json.dumps({"department": "finance", "steps": ["Review payout records."], "approvals": []})}}
        complete_plan = {
            "title": "Finance review checklist",
            "summary": "A short internal finance checklist.",
            "department": "finance",
            "steps": ["Review payout records."],
            "approvals": [],
        }
        complete = {"message": {"content": json.dumps(complete_plan)}}
        with patch.object(model_client, "_post", side_effect=[incomplete, complete]) as mocked:
            plan = model_client.build_plan("Prepare a finance checklist.", department="finance")
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(plan["department"], "finance")
        self.assertEqual(plan["title"], "Finance review checklist")

    def test_agent_registry_contains_only_planning_roles(self):
        from agent_runtime import list_agents
        agents = list_agents()
        self.assertEqual(len(agents), 8)
        self.assertTrue(all(agent["execution_enabled"] is False for agent in agents))

if __name__ == "__main__":
    unittest.main()