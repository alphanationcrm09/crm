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

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_plan_is_validated_and_never_executable(self, mocked):
        mocked.return_value = {'message': {'content': json.dumps({'title': 'SEO review', 'summary': 'Review the site', 'department': 'marketing', 'steps': ['Review pages'], 'approvals': []})}}
        plan = client.build_plan('Review website SEO')
        self.assertFalse(plan['execution_enabled'])
        self.assertEqual(plan['source'], 'local_ollama')

    @patch.dict(os.environ, {'ALPHA_OLLAMA_HOST': 'http://localhost:11434', 'ALPHA_OLLAMA_MODEL': 'qwen2.5:3b'})
    @patch.object(client, '_post')
    def test_invalid_department_rejected(self, mocked):
        mocked.return_value = {'message': {'content': json.dumps({'title': 'X', 'summary': 'Y', 'department': 'payments', 'steps': ['Do it'], 'approvals': []})}}
        with self.assertRaises(client.ModelResponseError):
            client.build_plan('Do something')

    def test_empty_request_rejected(self):
        with self.assertRaises(ValueError):
            client.build_plan(' ')

if __name__ == '__main__':
    unittest.main()