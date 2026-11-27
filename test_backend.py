"""Offline checks: no network requests or API credentials required."""
import json
import sys
import types
import unittest
from unittest.mock import patch

try:
    import openai
except ImportError:
    sys.modules['openai'] = types.SimpleNamespace(OpenAI=None)
try:
    import requests
except ImportError:
    sys.modules['requests'] = types.SimpleNamespace()

import canvas_monitor as cm

VALID = {
    'study_guide': ['Source-based point'],
    'quiz': [
        {
            'question': f'Question {i}?',
            'options': dict(A='a', B='b', C='c', D='d'),
            'answer': 'A',
            'explanation': 'Source explanation',
        }
        for i in range(3)
    ],
}


class BackendTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(cm.validate_output(VALID), VALID)

    def test_invalid(self):
        for value in [
            [],
            {},
            {'study_guide': ['x'], 'quiz': []},
            {**VALID, 'quiz': [dict(VALID['quiz'][0], answer='E')] * 3},
        ]:
            with self.assertRaises(ValueError):
                cm.validate_output(value)

    def test_failure_has_no_fallback(self):
        with patch.object(cm, 'OpenAI', side_effect=RuntimeError('failure')):
            result = cm.generate_study_guide_and_quiz('Photosynthesis', 'dummy')
        self.assertIn('error', result)
        self.assertNotIn('quiz', result)
        self.assertIn('duration_seconds', result['metadata'])

    def test_success_metadata(self):
        response = types.SimpleNamespace(
            model='test-model',
            choices=[
                types.SimpleNamespace(
                    message=types.SimpleNamespace(content=json.dumps(VALID))
                )
            ],
        )
        with patch.object(cm, 'OpenAI') as client:
            client.return_value.chat.completions.create.return_value = response
            result = cm.generate_study_guide_and_quiz('Source text', 'dummy', 'fixed-model')
        self.assertNotIn('error', result)
        self.assertEqual(result['metadata']['returned_model'], 'test-model')

    def test_bad_structure_not_published(self):
        response = types.SimpleNamespace(
            model='test',
            choices=[
                types.SimpleNamespace(
                    message=types.SimpleNamespace(content='{"quiz": "bad"}')
                )
            ],
        )
        with patch.object(cm, 'OpenAI') as client:
            client.return_value.chat.completions.create.return_value = response
            self.assertIn('error', cm.generate_study_guide_and_quiz('text', 'dummy'))

    def test_empty(self):
        self.assertIn('error', cm.generate_study_guide_and_quiz('', 'dummy'))


if __name__ == '__main__':
    unittest.main()
