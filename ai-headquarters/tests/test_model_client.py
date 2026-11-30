import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / 'model_client.py'
spec = importlib.util.spec_from_file_location('alpha_model_client', MODULE)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.payload).encode('utf-8')

def ceo_plan():
    return {
        'title': 'Alpha Nation 30-day roadmap',
        'summary': 'A four-week plan built around buyer acquisition and operational readiness.',
        'department': 'ceo',
        'weeks': [
            {
                'label': f'Week {week} · Days {1 + (week - 1) * 7}-{min(week * 7, 30)}',
                'objective': f'Week {week} objective',
                'tasks': [
                    {'task': f'Task {week}-{n}', 'owner': 'Operations/Team Lead', 'deliverable': 'Written work product', 'kpi': 'Record baseline and weekly completion', 'risk': 'Missing source data', 'mitigation': 'Verify source before decision'}
                    for n in range(1, 6)
                ],
            }
            for week in range(1, 5)
        ],
        'owner_decisions': ['Approve only after reviewing the proposed budget.'],
        'missing_information': ['Current buyer roster and buyer terms are not supplied.'],
        'approvals': ['Owner approval before any hiring or commercial outreach.'],
    }

class ModelClientTests(unittest.TestCase):
    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://127.0.0.1:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, 'urlopen')
    def test_model_health_check(self, mocked):
        mocked.return_value = FakeResponse({'models': [{'name': 'qwen2.5:3b'}]})
        result = client.check_model()
        self.assertTrue(result['model_available'])

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'https://remote.example', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    def test_remote_host_rejected(self):
        with self.assertRaises(ValueError):
            client.check_model()

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_ceo_plan_requires_four_weeks_and_twenty_tasks(self, mocked):
        mocked.return_value = {'message': {'content': json.dumps(ceo_plan())}}
        plan = client.build_plan('Create a 30-day execution roadmap', department='ceo')
        self.assertFalse(plan['execution_enabled'])
        self.assertEqual(plan['source'], 'local_ollama')
        self.assertEqual(len(plan['weeks']), 4)
        self.assertTrue(all(len(week['tasks']) == 5 for week in plan['weeks']))

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_invalid_ceo_roadmap_retried_once(self, mocked):
        invalid = ceo_plan()
        invalid['weeks'][0]['tasks'].pop()
        mocked.side_effect = [
            {'message': {'content': json.dumps(invalid)}},
            {'message': {'content': json.dumps(ceo_plan())}},
        ]
        result = client.build_plan('Create a 30-day execution roadmap', department='ceo')
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(len(result['weeks'][0]['tasks']), 5)

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_ceo_rejects_overlong_task_fields_and_repairs_once(self, mocked):
        invalid = ceo_plan()
        invalid['weeks'][0]['tasks'][0]['mitigation'] = 'This mitigation is much too long for the compact output contract'
        mocked.side_effect = [
            {'message': {'content': json.dumps(invalid)}},
            {'message': {'content': json.dumps(ceo_plan())}},
        ]
        result = client.build_plan('Create a concise 30-day roadmap', department='ceo')
        self.assertEqual(mocked.call_count, 2)
        self.assertFalse(result['execution_enabled'])

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_specialist_plan_remains_department_scoped(self, mocked):
        specialist = {
            'title': 'SEO audit plan',
            'summary': 'Review the public website and prepare an SEO backlog.',
            'department': 'marketing',
            'steps': ['Review page titles and descriptions.', 'Prepare prioritized keyword recommendations.'],
            'approvals': ['Owner review before publishing changes.'],
        }
        mocked.return_value = {'message': {'content': json.dumps(specialist)}}
        plan = client.build_plan('Review Alpha Nation SEO', department='marketing')
        self.assertEqual(plan['department'], 'marketing')
        self.assertEqual(len(plan['steps']), 2)
        self.assertFalse(plan['execution_enabled'])

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_wrong_department_rejected(self, mocked):
        specialist = {'title': 'X', 'summary': 'Y', 'department': 'payments', 'steps': ['Do it'], 'approvals': []}
        mocked.return_value = {'message': {'content': json.dumps(specialist)}}
        with self.assertRaises(client.ModelResponseError):
            client.build_plan('Do something', department='marketing')

    def test_empty_request_rejected(self):
        with self.assertRaises(ValueError):
            client.build_plan(' ')

    def test_oversized_request_rejected(self):
        with self.assertRaises(ValueError):
            client.build_plan('x' * (client.MAX_OWNER_REQUEST + 1), department='ceo')

if __name__ == '__main__':
    unittest.main()
