import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import seo_audit


class SEOAuditTests(unittest.TestCase):
    def test_canonicalize_rejects_external_and_private_routes(self):
        base = "https://alpha-ins.aalphanation.workers.dev"
        self.assertIsNone(seo_audit.canonicalize_url("https://example.com/page", base))
        self.assertIsNone(seo_audit.canonicalize_url("/admin", base))
        self.assertEqual(
            seo_audit.canonicalize_url("/final-expense?utm=1#top", base),
            base + "/final-expense",
        )

    def test_page_parser_extracts_technical_fields(self):
        html = """<!doctype html><html><head><title>Final Expense Insurance Guidance for Families</title>
        <meta name="description" content="Learn about final expense insurance and compare policy details.">
        <meta name="robots" content="index,follow"><link rel="canonical" href="https://alpha-ins.aalphanation.workers.dev/final-expense">
        <script type="application/ld+json">{}</script></head><body><h1>Final Expense Coverage</h1>
        <p>Information for people comparing coverage options and policy details.</p><img src="/a.png"><img src="/b.png" alt="Example"></body></html>"""
        parser = seo_audit.PageParser()
        parser.feed(html)
        page = parser.result("https://alpha-ins.aalphanation.workers.dev/final-expense", 200)
        self.assertIn("Final Expense", page["title"])
        self.assertEqual(page["h1_count"], 1)
        self.assertEqual(page["images_missing_alt"], 1)
        self.assertEqual(page["json_ld_blocks"], 1)
        self.assertTrue(page["canonical"].endswith("/final-expense"))

    def test_run_audit_is_deterministic_and_respects_same_origin_sitemap(self):
        base = "https://alpha-ins.aalphanation.workers.dev"
        sitemap = """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://alpha-ins.aalphanation.workers.dev/</loc></url>
        <url><loc>https://alpha-ins.aalphanation.workers.dev/final-expense</loc></url>
        <url><loc>https://example.com/external</loc></url>
        <url><loc>https://alpha-ins.aalphanation.workers.dev/admin</loc></url></urlset>"""
        home = """<html><head><title>Alpha Nation Information for U.S. Families and Consumers</title>
        <meta name="description" content="Explore insurance and service information for people across the United States.">
        <link rel="canonical" href="https://alpha-ins.aalphanation.workers.dev/"><script type="application/ld+json">{}</script></head><body><h1>Insurance and Service Information</h1><p>"""
        body = " ".join(["Educational information about coverage and consumer service choices."] * 30)
        home += body + "</p></body></html>"
        page = """<html><head><title>Final Expense Coverage Guide for U.S. Consumers</title>
        <meta name="description" content="Review final expense coverage, policy terms, beneficiary considerations and questions to ask.">
        <link rel="canonical" href="https://alpha-ins.aalphanation.workers.dev/final-expense"><script type="application/ld+json">{}</script></head><body><h1>Final Expense Insurance</h1><p>"""
        page += body + "</p></body></html>"
        data = {
            base + "/sitemap.xml": (200, sitemap),
            base + "/robots.txt": (200, "User-agent: *\\nAllow: /\\nDisallow: /api"),
            base + "/": (200, home),
            base + "/final-expense": (200, page),
        }
        def fake_fetch(url, timeout):
            if url not in data:
                raise seo_audit.AuditFetchError("unexpected URL")
            return data[url]
        report = seo_audit.run_audit(base, max_pages=10, fetcher=fake_fetch)
        self.assertEqual(report["pages_discovered"], 2)
        self.assertEqual(report["pages_crawled"], 2)
        self.assertEqual(report["issue_count"], 0)

    def test_write_report_creates_json_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            report = {"pages_discovered": 0, "pages_crawled": 0, "issues": []}
            output = seo_audit.write_report(report, Path(directory))
            self.assertTrue(output.exists())
            self.assertIn('"pages_crawled": 0', output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
