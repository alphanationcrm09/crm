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

    @patch.object(client, '_post')
    @patch.object(client, '_settings', side_effect=AssertionError('CEO playbook must not depend on Ollama'))
    def test_ceo_returns_four_weeks_and_twenty_tasks_without_ollama(self, settings_mock, post_mock):
        plan = client.build_plan('Create a practical 30-day execution roadmap', department='ceo')
        self.assertEqual(len(plan['weeks']), 4)
        self.assertEqual(sum(len(week['tasks']) for week in plan['weeks']), 20)
        self.assertFalse(plan['execution_enabled'])
        self.assertEqual(plan['source'], 'structured_playbook')
        self.assertEqual(plan['engine'], 'built_in_ceo_playbook')
        post_mock.assert_not_called()
        settings_mock.assert_not_called()

    def test_ceo_tasks_include_all_required_fields_and_compact_values(self):
        plan = client.build_plan('Prioritize direct buyers and approved policies', department='ceo')
        required = ('task', 'owner', 'deliverable', 'kpi', 'risk', 'mitigation')
        for week in plan['weeks']:
            self.assertEqual(len(week['tasks']), 5)
            for task in week['tasks']:
                self.assertEqual(set(task), set(required))
                self.assertTrue(all(isinstance(task[field], str) and task[field].strip() for field in required))
                self.assertLessEqual(len(task['task'].split()), 8)
                self.assertLessEqual(len(task['owner'].split()), 3)
                self.assertLessEqual(len(task['deliverable'].split()), 5)
                self.assertLessEqual(len(task['kpi'].split()), 5)
                self.assertLessEqual(len(task['risk'].split()), 4)
                self.assertLessEqual(len(task['mitigation'].split()), 5)

    def test_ceo_playbook_names_unknowns_and_approval_gates(self):
        plan = client.build_plan('Create a 30-day plan', department='ceo')
        self.assertTrue(plan['missing_information'])
        self.assertTrue(plan['owner_decisions'])
        self.assertTrue(plan['approvals'])
        text = json.dumps(plan).lower()
        self.assertIn('direct-buyer', text)
        self.assertIn('twelve-agent', text)
        self.assertIn('baseline', text)
        self.assertFalse(plan['execution_enabled'])

    def test_ceo_validator_rejects_incomplete_roadmap(self):
        plan = client.build_plan('Create a roadmap', department='ceo')
        plan['weeks'][0]['tasks'].pop()
        payload = {'message': {'content': json.dumps(plan)}}
        with self.assertRaises(client.ModelResponseError):
            client._parse_plan_result(payload, 'ceo', 'HQ CEO Playbook v1')

    def test_ceo_validator_rejects_overlong_task_fields(self):
        plan = client.build_plan('Create a roadmap', department='ceo')
        plan['weeks'][0]['tasks'][0]['mitigation'] = 'This mitigation is much too long for the compact output contract'
        payload = {'message': {'content': json.dumps(plan)}}
        with self.assertRaises(client.ModelResponseError):
            client._parse_plan_result(payload, 'ceo', 'HQ CEO Playbook v1')

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_marketing_plan_has_four_weeks_and_eight_owned_tasks(self, mocked):
        task = {
            'task': 'Research high-intent buyer keywords',
            'owner': 'Marketing & Growth',
            'deliverable': 'Prioritized keyword map',
            'kpi': 'Increase inquiries by 20% within 2 weeks',
            'risk': 'Unverified search intent',
            'mitigation': 'Validate with buyer interviews',
        }
        weeks = [
            {'label': 'Week ' + str(i), 'objective': 'Build evidence before launch.', 'tasks': [dict(task) for _ in range(2)]}
            for i in range(1, 5)
        ]
        specialist = {
            'title': 'Marketing & Growth | 30-Day B2B Plan',
            'summary': 'A buyer-focused plan with measured website and content work.',
            'department': 'Marketing & Growth',
            'weeks': weeks,
            'owner_decisions': [],
            'missing_information': [],
            'approvals': [],
        }
        mocked.return_value = {'message': {'content': json.dumps(specialist)}}
        plan = client.build_plan('Review Alpha Nation marketing', department='marketing')
        self.assertEqual(plan['department'], 'marketing')
        self.assertEqual(len(plan['weeks']), 4)
        self.assertEqual(sum(len(week['tasks']) for week in plan['weeks']), 8)
        self.assertEqual(plan['weeks'][0]['tasks'][0]['kpi'], 'Track inquiries')
        self.assertTrue(plan['owner_decisions'])
        self.assertTrue(plan['missing_information'])
        self.assertTrue(plan['approvals'])
        self.assertFalse(plan['execution_enabled'])
        self.assertEqual(plan['source'], 'local_ollama')
        system_prompt = mocked.call_args.args[1]['messages'][0]['content']
        self.assertIn('B2B acquisition', system_prompt)
        self.assertIn('Do not publish', system_prompt)

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_marketing_normalizes_invented_owner_titles(self, mocked):
        task = {
            'task': 'Research high-intent buyer keywords',
            'owner': 'SEO Specialist',
            'deliverable': 'Prioritized keyword map',
            'kpi': 'Baseline keyword coverage',
            'risk': 'Unverified search intent',
            'mitigation': 'Validate with buyer interviews',
        }
        weeks = [
            {'label': 'Week ' + str(i), 'objective': 'Build evidence before launch.', 'tasks': [dict(task) for _ in range(2)]}
            for i in range(1, 5)
        ]
        specialist = {
            'title': 'Marketing plan',
            'summary': 'Test normalization of a model-generated job title.',
            'department': 'Marketing & Growth',
            'weeks': weeks,
            'owner_decisions': [],
            'missing_information': [],
            'approvals': [],
        }
        mocked.return_value = {'message': {'content': json.dumps(specialist)}}
        plan = client.build_plan('Review Alpha Nation marketing', department='marketing')
        self.assertEqual(plan['department'], 'marketing')
        self.assertEqual(plan['weeks'][0]['tasks'][0]['owner'], 'Marketing & Growth')

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_wrong_department_rejected(self, mocked):
        specialist = {'title': 'X', 'summary': 'Y', 'department': 'payments', 'steps': ['Do it'], 'approvals': []}
        mocked.return_value = {'message': {'content': json.dumps(specialist)}}
        with self.assertRaises(client.ModelResponseError):
            client.build_plan('Do something', department='operations')

    def test_empty_request_rejected(self):
        with self.assertRaises(ValueError):
            client.build_plan(' ')

    def test_oversized_request_rejected(self):
        with self.assertRaises(ValueError):
            client.build_plan('x' * (client.MAX_OWNER_REQUEST + 1), department='ceo')

if __name__ == '__main__':
    unittest.main()

[executed on device: Bird (a3c06f5c-c92b-4d5d-aebd-5dc3ed35df51)]