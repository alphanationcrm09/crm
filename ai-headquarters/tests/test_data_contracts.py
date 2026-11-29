import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_contracts import (
    DataContractError,
    build_headquarters_snapshot,
    build_source_summary,
    unavailable_source_summary,
    validate_aggregate_rows,
)


class DataContractTests(unittest.TestCase):
    def test_accepts_only_allowlisted_crm_aggregate_rows(self):
        rows = [{"metric": "policies", "category": "Approved", "total": 55}]
        self.assertEqual(validate_aggregate_rows("crm", rows), rows)

    def test_accepts_website_aggregate_rows(self):
        rows = [{"metric": "inquiries", "category": "new", "total": 4}]
        self.assertEqual(validate_aggregate_rows("website", rows), rows)

    def test_rejects_row_level_or_extra_fields(self):
        row = {"metric": "policies", "category": "Approved", "total": 1, "customer_name": "Example"}
        with self.assertRaises(DataContractError):
            validate_aggregate_rows("crm", [row])

    def test_rejects_unapproved_metric(self):
        with self.assertRaises(DataContractError):
            validate_aggregate_rows("crm", [{"metric": "customers", "category": "all", "total": 5}])

    def test_rejects_invalid_totals(self):
        for total in (-1, True, 1.5, "5"):
            with self.subTest(total=total), self.assertRaises(DataContractError):
                validate_aggregate_rows("website", [{"metric": "agents", "category": "active", "total": total}])

    def test_rejects_unbounded_or_non_list_payload(self):
        with self.assertRaises(DataContractError):
            validate_aggregate_rows("crm", {})
        with self.assertRaises(DataContractError):
            validate_aggregate_rows("crm", [{"metric": "policies", "category": "A", "total": 1}] * 101)

    def test_summary_contains_only_aggregate_data(self):
        summary = build_source_summary("crm", [
            {"metric": "policies", "category": "Submitted", "total": 38},
            {"metric": "policies", "category": "Approved", "total": 55},
        ], "2026-11-29T00:00:00Z")
        self.assertEqual(summary["metrics"]["policies"][0]["category"], "Approved")
        self.assertFalse(summary["record_level_data_included"])

    def test_unavailable_is_not_reported_as_zero(self):
        result = unavailable_source_summary("crm", "permission_denied")
        self.assertEqual(result["status"], "unavailable")
        self.assertIsNone(result["metrics"])

    def test_snapshot_keeps_sources_separate_and_actions_disabled(self):
        result = build_headquarters_snapshot(
            crm_rows=[{"metric": "policies", "category": "Approved", "total": 55}],
            website_rows=[{"metric": "inquiries", "category": "new", "total": 4}],
            generated_at="2026-11-29T00:00:00Z",
        )
        self.assertEqual(result["sources"]["crm"]["metrics"]["policies"][0]["total"], 55)
        self.assertEqual(result["sources"]["website"]["metrics"]["inquiries"][0]["total"], 4)
        self.assertFalse(result["customer_level_data_included"])
        self.assertEqual(result["automated_actions_executed"], 0)


    def test_dashboard_has_separate_tab_session_connection_controls(self):
        html = (ROOT / "index.html").read_text()
        self.assertIn('id="connect-crm"', html)
        self.assertIn('id="connect-website"', html)
        self.assertIn('type="module" src="./connectors.js"', html)
        self.assertIn("browser tab session", html)
        self.assertIn("restored after page refresh", html)

    def test_browser_connector_uses_only_approved_aggregate_metrics(self):
        source = (ROOT / "connectors.js").read_text()
        self.assertIn("persistSession: true", source)
        self.assertIn("storage: window.sessionStorage", source)
        self.assertIn("restoreSession(source)", source)
        self.assertIn("getSession()", source)
        self.assertIn("signInWithPassword", source)
        self.assertIn("challengeAndVerify", source)
        self.assertIn("functions.invoke", source)
        self.assertIn("customer_level_data_included !== false", source)
        self.assertIn("const url = config.url;", source)
        self.assertNotIn("localStorage", source)
        self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY", source)
        self.assertIn("sb_publishable_", source)
        self.assertLess(source.index("renderMetrics(source, payload);"), source.index("sessions.set(source, client);"))
        self.assertIn("if (!node) return;", source)
        self.assertNotIn('anon-" + source', source)

    def test_website_connector_preserves_auth_and_minimal_select(self):
        source = (ROOT.parent / "supabase/functions/ai-hq-website-metrics/index.ts").read_text()
        self.assertIn("supabase.auth.getUser", source)
        self.assertIn('from(source.table)\n        .select("id,created_at,status")', source)
        self.assertIn("AI_HQ_ALLOWED_ORIGIN", source)
        self.assertIn("Authorization: authorization", source)
        self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY", source)
        self.assertNotIn('.select("*")', source)
        self.assertIn("automated_actions_executed: 0", source)

    def test_crm_connector_uses_user_jwt_and_no_elevated_key(self):
        source = (ROOT.parent / "supabase/functions/ai-hq-crm-metrics/index.ts").read_text()
        self.assertIn("supabase.auth.getUser", source)
        self.assertIn("Authorization: authorization", source)
        self.assertIn("AI_HQ_ALLOWED_ORIGIN", source)
        self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY", source)
        self.assertNotIn('.select("*")', source)
        self.assertIn('supabase.rpc("is_admin_or_owner")', source)
        self.assertIn('hasAal2 = claims.aal === "aal2"', source)
        self.assertIn('adminData === true && hasAal2', source)
        self.assertIn('if (source.adminOnly && !isAdmin) continue;', source)


if __name__ == "__main__":
    unittest.main()
