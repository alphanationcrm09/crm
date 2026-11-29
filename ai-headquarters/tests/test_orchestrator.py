import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / 'orchestrator.py'
spec = importlib.util.spec_from_file_location('alpha_orchestrator', MODULE)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)

class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_base, self.old_data = planner.BASE, planner.DATA
        planner.BASE = Path(self.temp.name)
        planner.DATA = planner.BASE / 'data'
        planner.TASKS = planner.DATA / 'tasks.json'
        planner.AUDIT = planner.DATA / 'audit.jsonl'

    def tearDown(self):
        planner.BASE, planner.DATA = self.old_base, self.old_data
        planner.TASKS = planner.DATA / 'tasks.json'
        planner.AUDIT = planner.DATA / 'audit.jsonl'
        self.temp.cleanup()

    def test_routes_marketing(self):
        self.assertEqual(planner.route('Research SEO keywords and write content')[0], 'marketing')

    def test_routes_finance(self):
        self.assertEqual(planner.route('Reconcile policy commissions and payouts')[0], 'finance')

    def test_restricted_actions_require_approval(self):
        task = planner.add_task('Send SMS campaign to customers')
        self.assertEqual(task['risk'], 'approval_required')
        self.assertEqual(task['status'], 'awaiting_approval')
        self.assertFalse(task['execution_enabled'])

    def test_routine_task_is_queued_not_executed(self):
        task = planner.add_task('Review website SEO performance')
        self.assertEqual(task['status'], 'queued')
        self.assertFalse(task['execution_enabled'])

    def test_audit_event_written(self):
        task = planner.add_task('Check CRM for missing policy fields')
        events = planner.AUDIT.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(events), 1)
        self.assertEqual(__import__('json').loads(events[0])['task_id'], task['id'])

    def test_empty_task_rejected(self):
        with self.assertRaises(ValueError):
            planner.add_task('   ')

if __name__ == '__main__':
    unittest.main()