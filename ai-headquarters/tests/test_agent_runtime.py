import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "agent_runtime.py"
spec = importlib.util.spec_from_file_location("alpha_agent_runtime", MODULE)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)

class AgentRuntimeTests(unittest.TestCase):
    def test_eight_roles_are_registered(self):
        agents = runtime.list_agents()
        self.assertEqual(len(agents), 8)
        self.assertEqual(agents[0]["department"], "ceo")
        self.assertEqual(agents[0]["runtime"], "built_in_ceo_playbook")
        self.assertTrue(all(agent["runtime"] == "shared_local_ollama" for agent in agents[1:]))
        self.assertTrue(all(agent["execution_enabled"] is False for agent in agents))

    @patch.object(runtime, "build_plan")
    def test_department_plan_uses_matching_profile(self, mocked):
        mocked.return_value = {"title": "SEO audit", "department": "marketing", "execution_enabled": False}
        result = runtime.create_plan("Review SEO", "marketing")
        mocked.assert_called_once_with("Review SEO", department="marketing")
        self.assertEqual(result["agent_name"], "Marketing & Growth")
        self.assertFalse(result["execution_enabled"])

    @patch.object(runtime, "build_plan")
    def test_ceo_plan_uses_explicit_ceo_profile(self, mocked):
        mocked.return_value = {"title": "Priorities", "department": "ceo", "execution_enabled": False}
        result = runtime.create_plan("Review company priorities")
        mocked.assert_called_once_with("Review company priorities", department="ceo")
        self.assertEqual(result["agent_id"], "ceo")

    def test_unknown_agent_rejected(self):
        with self.assertRaises(ValueError):
            runtime.create_plan("Review this", "payments")

    def test_empty_request_rejected(self):
        with self.assertRaises(ValueError):
            runtime.create_plan("  ")

if __name__ == "__main__":
    unittest.main()
