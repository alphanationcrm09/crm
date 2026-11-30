import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import local_worker


class LocalWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
        self.reports = []
        def fake_audit(site_url, max_pages, timeout):
            return {"pages_crawled": 12, "issue_count": 3, "website": site_url}
        def fake_write(report, output_dir):
            output_dir.mkdir(parents=True, exist_ok=True)
            path = output_dir / "test-report.json"
            path.write_text("{}", encoding="utf-8")
            self.reports.append(path)
            return path
        self.worker = local_worker.LocalWorker(
            root=Path(self.temp.name),
            audit_fn=fake_audit,
            report_fn=fake_write,
            clock=lambda: self.now,
        )
        self.addCleanup(self.worker.close)

    def test_first_run_is_due_and_writes_real_report_metadata(self):
        self.assertTrue(self.worker.is_due())
        result = self.worker.run_once()
        self.assertEqual(result["status"], "completed")
        state = self.worker.load_state()
        self.assertEqual(state["last_report_page_count"], 12)
        self.assertEqual(state["last_report_issue_count"], 3)
        self.assertTrue(Path(state["last_report_path"]).exists())

    def test_successful_audit_is_not_repeated_for_24_hours(self):
        self.worker.run_once()
        self.assertFalse(self.worker.is_due(self.now + timedelta(hours=23)))
        self.assertTrue(self.worker.is_due(self.now + timedelta(hours=24)))

    def test_failure_retries_after_one_hour_without_claiming_success(self):
        def failing(*args, **kwargs):
            raise OSError("Do not persist remote content in state.")
        self.worker.audit_fn = failing
        result = self.worker.run_once()
        self.assertEqual(result["status"], "failed")
        state = self.worker.load_state()
        self.assertIsNone(state.get("last_success_at"))
        self.assertEqual(state["last_error"], "OSError")
        self.assertFalse(self.worker.is_due(self.now + timedelta(minutes=59)))
        self.assertTrue(self.worker.is_due(self.now + timedelta(hours=1)))

    def test_site_url_must_match_alpha_nation_host_allowlist(self):
        with self.assertRaises(ValueError):
            local_worker.LocalWorker(root=Path(self.temp.name), site_url="https://example.com")


if __name__ == "__main__":
    unittest.main()
