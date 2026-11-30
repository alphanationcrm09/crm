import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone

from campaign_catalog import CAMPAIGNS, find_campaign, qualify_inquiry
from content_drafter import validate_draft
from seo_auditor import PageParser, _page_audit, _sitemap_urls
from automation_daemon import SCHEDULE, is_due

class CampaignCatalogueTests(unittest.TestCase):
    def test_all_requested_campaigns_are_registered(self):
        labels = {item["label"] for item in CAMPAIGNS.values()}
        for label in (
            "Life Insurance", "Final Expense", "Home Insurance", "Mortgage Protection",
            "Term Life Insurance", "Whole Life Insurance", "Auto Insurance",
            "ACA Health Insurance", "Medicare", "Solar", "Debt Settlement",
        ):
            self.assertIn(label, labels)

    def test_aliases_map_to_canonical_campaigns(self):
        self.assertEqual(find_campaign("ACA"), "aca_health")
        self.assertEqual(find_campaign("Debt Relief"), "debt_settlement")
        self.assertEqual(find_campaign("Final Expense Insurance"), "final_expense")

    def test_intake_completeness_is_not_mistaken_for_agent_qualification(self):
        valid = {
            "campaign": "Final Expense",
            "full_name": "Jordan Sample",
            "phone": "+1 (555) 222-3333",
            "state": "TX",
            "contact_consent": True,
            "referral_consent": True,
        }
        result = qualify_inquiry(valid)
        self.assertTrue(result["intake_complete"])
        self.assertFalse(result["qualified"])
        self.assertFalse(result["handoff_ready"])
        self.assertEqual(result["status"], "needs_human_review")
        self.assertEqual(result["campaign_id"], "final_expense")
        self.assertEqual(result["qualification_scope"], "intake_completeness_only_not_insurance_or_service_eligibility")
        valid["contact_consent"] = False
        self.assertFalse(qualify_inquiry(valid)["intake_complete"])

    def test_no_referral_consent_never_allows_partner_handoff(self):
        result = qualify_inquiry({"campaign":"Final Expense","full_name":"Jordan Sample","phone":"5552223333","state":"TX","contact_consent":True,"referral_consent":False,"licensed_agent_verified":True})
        self.assertTrue(result["intake_complete"])
        self.assertFalse(result["handoff_ready"])
        self.assertEqual(result["status"], "needs_human_review")

    def test_regulated_campaigns_always_require_human_review(self):
        for campaign in ("Medicare", "ACA Health Insurance", "Debt Settlement", "Solar"):
            result = qualify_inquiry({"campaign":campaign,"full_name":"Jordan Sample","phone":"5552223333","state":"TX","contact_consent":True,"referral_consent":True,"licensed_agent_verified":True})
            self.assertTrue(result["intake_complete"])
            self.assertFalse(result["handoff_ready"])
            self.assertEqual(result["status"], "needs_human_review")

    def test_unknown_campaign_is_not_qualified(self):
        result = qualify_inquiry({
            "campaign": "Unknown service", "full_name": "Jordan Sample",
            "phone": "5552223333", "state": "TX", "contact_consent": True,
        })
        self.assertFalse(result["qualified"])
        self.assertFalse(result["checks"]["campaign_recognized"])

class SeoAuditorTests(unittest.TestCase):
    def test_parser_reads_title_description_canonical_h1_and_alt(self):
        parser = PageParser()
        parser.feed(
            '<html><head><title>Sample page title</title>'
            '<meta name="description" content="A useful description for this page.">'
            '<link rel="canonical" href="https://example.com/sample"></head>'
            '<body><h1>Sample heading</h1><img src="/a.png" alt="A sample image"></body></html>'
        )
        self.assertEqual(" ".join(parser.title), "Sample page title")
        self.assertEqual(parser.h1_count, 1)
        self.assertTrue(parser.description)
        self.assertTrue(parser.canonical)
        self.assertEqual(parser.images_without_alt, 0)

    def test_page_audit_surfaces_missing_alt_and_noindex(self):
        html = (
            '<html><head><title>A sufficiently detailed title for testing</title>'
            '<meta name="description" content="This is a sufficiently descriptive meta description for a public page that helps visitors understand the contents.">'
            '<meta name="robots" content="noindex"><link rel="canonical" href="https://example.com/"></head>'
            '<body><h1>Heading</h1><img src="/hero.png"></body></html>'
        )
        result = _page_audit("https://example.com/", {"status": 200, "elapsed_ms": 12, "body": html})
        self.assertIn("Page declares noindex; verify that this is intentional.", result["findings"])
        self.assertEqual(result["images_without_alt"], 1)

    def test_sitemap_rejects_other_hosts_and_http_urls(self):
        xml = (
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://example.com/</loc></url>'
            '<url><loc>https://evil.example/path</loc></url>'
            '<url><loc>http://example.com/insecure</loc></url>'
            '</urlset>'
        )
        self.assertEqual(_sitemap_urls(xml, "example.com"), ["https://example.com/"])

class ContentDraftTests(unittest.TestCase):
    def setUp(self):
        self.draft = {
            "title": "Understanding Common Final Expense Coverage Questions",
            "meta_description": "Learn the general questions people often review when exploring final expense coverage and what to confirm with a licensed professional.",
            "primary_keyword": "final expense coverage questions",
            "excerpt": "A neutral introduction to common questions.",
            "body_markdown": " ".join(["This educational article explains general questions and reminds readers to verify details with a properly licensed professional."] * 40),
            "faqs": [
                {"question": "What should I compare?", "answer": "Review the policy terms and ask a licensed professional to explain them."},
                {"question": "Are options identical in every state?", "answer": "Availability and rules can vary by state and provider."},
                {"question": "Does this article provide advice?", "answer": "No. It is general information, not an eligibility decision or recommendation."},
            ],
        }

    def test_valid_educational_draft_is_kept_unpublished(self):
        result = validate_draft(self.draft, "final_expense")
        self.assertEqual(result["status"], "draft_requires_compliance_review")
        self.assertFalse(result["publish_enabled"])
        self.assertTrue(result["compliance"]["human_review_required"])

    def test_unsupported_absolute_claims_are_rejected(self):
        draft = dict(self.draft)
        draft["body_markdown"] = draft["body_markdown"] + " Guaranteed coverage for everyone."
        with self.assertRaises(Exception):
            validate_draft(draft, "final_expense")

class LeadPipelineContractTests(unittest.TestCase):
    def test_crm_leads_view_exposes_website_campaign_and_consent_fields(self):
        crm_index = Path(__file__).resolve().parents[2] / "index.html"
        source = crm_index.read_text(encoding="utf-8")
        for field in ("campaign_interest", "qualification_status", "agent_assignment_status", "assigned_agent_name", "assigned_agent_email", "assigned_agent_phone", "contact_consent", "referral_consent", "email"):
            self.assertIn(field, source)

    def test_crm_migration_keeps_marketing_consent_separate(self):
        migration = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "20261130174455_website_lead_intake_fields.sql"
        source = migration.read_text(encoding="utf-8")
        self.assertIn("contact_consent boolean not null default false", source)
        self.assertIn("marketing_consent boolean not null default false", source)
        self.assertIn("website_submission_id", source)

    def test_crm_intake_requires_separate_referral_consent_for_handoff(self):
        function = Path(__file__).resolve().parents[2] / "supabase" / "functions" / "website-lead-intake" / "index.ts"
        source = function.read_text(encoding="utf-8")
        self.assertIn("REFERRAL_CONSENT_TEXT", source)
        self.assertIn("referral_consent: referralConsent", source)
        self.assertIn("marketing_consent: false", source)
        self.assertIn("requiresHumanComplianceReview", source)
        self.assertIn("Agent assignment does not match referral consent, state or campaign authority.", source)
        self.assertIn("CAMPAIGN_ALIASES", source)
        self.assertIn("assigned_agent_line_of_authority", source)

    def test_crm_migration_stores_referral_evidence_separately(self):
        migration = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "20261130233000_website_lead_referral_consent.sql"
        source = migration.read_text(encoding="utf-8")
        for field in ("referral_consent", "referral_consent_at", "referral_consent_text", "referral_consent_source"):
            self.assertIn(field, source)

    def test_crm_assignment_migration_requires_referral_consent(self):
        migration = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "20261130234501_website_lead_agent_assignment.sql"
        source = migration.read_text(encoding="utf-8")
        self.assertIn("leads_agent_assignment_consent_check", source)
        self.assertIn("referral_consent = true", source)
        self.assertIn("agent_assignment_status", source)

class AutomationScheduleTests(unittest.TestCase):
    def test_first_run_is_due(self):
        now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        self.assertTrue(is_due({"last_success": {}}, "seo_audit", now))

    def test_job_is_not_due_before_interval(self):
        now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        state = {"last_success": {"seo_audit": (now - timedelta(hours=1)).isoformat()}}
        self.assertFalse(is_due(state, "seo_audit", now))

    def test_job_becomes_due_after_interval(self):
        now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        state = {"last_success": {"seo_audit": (now - SCHEDULE["seo_audit"] - timedelta(seconds=1)).isoformat()}}
        self.assertTrue(is_due(state, "seo_audit", now))

if __name__ == "__main__":
    unittest.main()