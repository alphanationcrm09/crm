import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / 'department_manager.py'
spec = importlib.util.spec_from_file_location('alpha_departments', MODULE)
manager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manager)

class DepartmentManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_data, self.old_tasks = manager.DATA, manager.TASKS
        manager.DATA = Path(self.temp.name) / 'data'
        manager.TASKS = manager.DATA / 'tasks.json'

    def tearDown(self):
        manager.DATA, manager.TASKS = self.old_data, self.old_tasks
        self.temp.cleanup()

    def test_all_eight_departments_are_registered(self):
        self.assertEqual(len(manager.department_overview([])), 8)

    def test_overview_counts_tasks_by_department_and_status(self):
        rows = manager.department_overview([{'department': 'finance', 'status': 'queued'}, {'department': 'finance', 'status': 'completed'}])
        finance = next(row for row in rows if row['id'] == 'finance')
        self.assertEqual(finance['task_count'], 2)
        self.assertEqual(finance['status_counts'], {'queued': 1, 'completed': 1})

    def test_daily_report_does_not_invent_business_metrics(self):
        report = manager.daily_report([{'department': 'marketing', 'status': 'queued', 'risk': 'routine'}], '2026-11-29T00:00:00+00:00')
        self.assertEqual(report['total_tasks'], 1)
        self.assertIsNone(report['business_metrics']['sales'])
        self.assertEqual(report['automated_actions_executed'], 0)

    def test_status_update_persists_and_audits(self):
        manager.DATA.mkdir(parents=True)
        manager.TASKS.write_text(json.dumps([{'id': 'abc', 'status': 'queued', 'execution_enabled': False}]), encoding='utf-8')
        updated = manager.update_task_status('abc', 'in_progress')
        self.assertEqual(updated['status'], 'in_progress')
        audit = (manager.DATA / 'audit.jsonl').read_text(encoding='utf-8')
        self.assertIn('task_status_updated', audit)

    def test_invalid_status_rejected(self):
        with self.assertRaises(ValueError):
            manager.update_task_status('abc', 'run_now')

    def test_unknown_task_rejected(self):
        with self.assertRaises(ValueError):
            manager.update_task_status('missing', 'completed')

if __name__ == '__main__':
    unittest.main()