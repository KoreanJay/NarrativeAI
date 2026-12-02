import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import agents
from run_multi_agent import load_cases, review_and_summary


class FakeResponse:
    def __init__(self, body):
        self.body = json.dumps(body).encode('utf-8')
    def __enter__(self):
        return self
    def __exit__(self, *a):
        pass
    def read(self, limit):
        return self.body


class MultiAgentTests(unittest.TestCase):
    def test_parse_quote_validation(self):
        raw = json.dumps({'score': 2, 'evidence_quote': '산책', 'explanation': '원문에 있다'})
        self.assertEqual(agents.parse_rating(raw, '친구와 산책했다')["score"], 2)
        with self.assertRaises(agents.AgentError):
            agents.parse_rating(raw, '친구와 공부했다')

    def test_openai_adapter(self):
        output = {'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': '{"score":2,"evidence_quote":"산책","explanation":"근거"}'}]}]}
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'fake-key'}), patch.object(agents.request, 'urlopen', return_value=FakeResponse(output)) as client:
            result = agents._call_openai('prompt', 'sample-model')
        self.assertIn('"score":2', result)
        req = client.call_args.args[0]
        self.assertEqual(req.full_url, 'https://api.openai.com/v1/responses')
        self.assertEqual(json.loads(req.data)['store'], False)

    def test_anthropic_adapter(self):
        output = {'content': [{'type': 'text', 'text': '{"score":1}'}]}
        with patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'fake-key'}), patch.object(agents.request, 'urlopen', return_value=FakeResponse(output)) as client:
            result = agents._call_anthropic('prompt', 'sample-model')
        self.assertEqual(result, '{"score":1}')
        self.assertEqual(client.call_args.args[0].full_url, 'https://api.anthropic.com/v1/messages')

    def test_load_cases(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'cases.csv'
            path.write_text('case_id,narrative\na,가상 서사\nb,두 번째\n', encoding='utf-8')
            self.assertEqual(len(load_cases(path, 1)), 1)

    def test_review_trigger(self):
        rows = [
            {'case_id': 'a', 'dimension': 'agency', 'agent': 'A', 'repeat': 1, 'status': 'ok', 'score': 3},
            {'case_id': 'a', 'dimension': 'agency', 'agent': 'B', 'repeat': 1, 'status': 'ok', 'score': 4},
        ]
        queue, report = review_and_summary(rows)
        self.assertEqual(len(queue), 1)
        self.assertIn('between_model_disagreement', queue[0]['reason'])
        self.assertEqual(report['cross_model_exact_agreement_pct'], 0)


if __name__ == '__main__':
    unittest.main()
