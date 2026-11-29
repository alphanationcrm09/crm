import pathlib
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "index.html"

class DashboardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.scripts = 0
        self.external_assets = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "script":
            self.scripts += 1
        for key in ("src", "href"):
            value = attrs.get(key, "")
            if value.startswith(("http://", "https://", "//")):
                self.external_assets.append(value)

class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = DASHBOARD.read_text(encoding="utf-8")
        cls.parser = DashboardParser()
        cls.parser.feed(cls.html)

    def test_dashboard_has_required_controls(self):
        self.assertIn("Alpha Nation AI Headquarters", self.html)
        self.assertTrue({"taskForm", "taskInput", "taskList", "taskCount", "clearTasks"}.issubset(self.parser.ids))

    def test_all_departments_are_present(self):
        for name in ("AI CEO", "Marketing & Growth", "Sales & Acquisition", "Operations", "Finance", "Technology", "Customer Care", "Compliance & QA"):
            self.assertIn(name, self.html)


    def test_department_role_selector_covers_all_eight_roles(self):
        self.assertIn('id="agentSelect"', self.html)
        for role in ("ceo", "marketing", "acquisition", "operations", "finance", "technology", "customer_care", "compliance"):
            self.assertIn('value="' + role + '"', self.html)

    def test_local_runtime_updates_dashboard_status(self):
        for control in ("aiRoleCount", "aiRoleNote", "aiModelStatus", "aiModelDetail", "connectLocalAi", "disconnectLocalAi"):
            self.assertIn('id="' + control + '"', self.html)
        self.assertIn("function setRuntimeState(isConnected, model='')", self.html)
        self.assertIn("data.agents.length!==8", self.html)
        self.assertIn("agent:selectedAgent", self.html)

    def test_ai_request_is_captured_before_input_is_cleared(self):
        handler = self.html.indexOf("const request=document.getElementById('taskInput').value.trim()")
        clear = self.html.indexOf("document.getElementById('taskInput').value='';", handler)
        self.assertGreaterEqual(handler, 0)
        self.assertGreater(clear, handler)
        queue_handler = self.html.index("tasks.unshift({text,department:selectedRole")
        queue_clear = self.html.find("$('taskInput').value='';", queue_handler)
        self.assertEqual(queue_clear, -1)

    def test_all_department_cards_reflect_runtime_readiness(self):
        for role in ("ceo", "marketing", "acquisition", "operations", "finance", "technology", "customer_care", "compliance"):
            self.assertIn('data-agent-status="' + role + '"', self.html)
        self.assertIn("document.querySelectorAll('[data-agent-status]')", self.html)

    def test_dashboard_includes_compliance_and_daily_report(self):
        self.assertIn('Compliance & QA', self.html)
        self.assertIn('Daily operations report', self.html)
        self.assertIn('reportTotal', self.html)
        self.assertIn('reportDepartments', self.html)

    def test_prototype_discloses_runtime_is_not_active_and_connections_are_dynamic(self):
        self.assertIn("These read-only integrations are separate from the local AI runtime.", self.html)
        self.assertIn('id="connectionSummary"', self.html)
        self.assertIn('id="connectedSystems"', self.html)
        self.assertIn('alpha-hq-connection-state', self.html)
        self.assertNotIn("Not connected to live systems", self.html)

    def test_tasks_are_local_only(self):
        self.assertIn("localStorage", self.html)
        self.assertIn("Local demo task", self.html)

    def test_owner_welcome_greeting_is_present(self):
        self.assertIn('Hey Khanum, welcome!', self.html)
        self.assertIn('Your Alpha Nation headquarters is ready.', self.html)

    def test_dashboard_uses_official_alpha_nation_website_logo(self):
        self.assertIn('aria-label="Alpha Nation wolf emblem"', self.html)
        self.assertIn('<svg class="brand-logo" viewBox="0 0 220 240"', self.html)
        self.assertNotIn("data:image/png;base64,", self.html)
        self.assertNotIn("raw.githubusercontent.com/alphanationcrm09/alpha-nation-website", self.html)

    def test_dashboard_uses_approved_brand_palette(self):
        for token in ("--bg:#F4F8FC", "--panel:#FFFFFF", "--navy:#142B4A", "--orchid:#C078A2", "--text:#202B3A"):
            self.assertIn(token, self.html)
        for retired_color in ("#03070D", "#087DFF", "#45D5FF"):
            self.assertNotIn(retired_color, self.html)

    def test_no_external_runtime_dependencies(self):
        self.assertEqual(self.parser.external_assets, [])

    def test_embedded_script_exists(self):
        self.assertGreaterEqual(self.parser.scripts, 1)

if __name__ == "__main__":
    unittest.main()
