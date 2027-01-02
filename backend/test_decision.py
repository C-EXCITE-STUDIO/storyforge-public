import json
import unittest
from unittest.mock import patch
import offline_fixture
from app import create_app


class DecisionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = create_app().test_client()

    def send(self, **kwargs):
        body = dict(actor='A', goal='home', context='sea', limits='no boat',
                    options=['wait', 'walk'], consent=True, text='private')
        body.update(kwargs)
        return self.api.post('/api/editor/decision', json=body)

    @patch.dict('os.environ', TYPESAFE_API_KEY='test-only')
    @patch('app.services.decision.urllib.request.build_opener')
    def test_scope(self, opener):
        conn = opener.return_value.open
        raw = conn.return_value.__enter__.return_value.read
        raw.return_value = json.dumps(dict(answers=dict(move=dict(
            type='choice', choice='B', probabilities={'A': .25, 'B': .75})))).encode()
        self.assertEqual(self.send().json['data']['index'], 1)
        req = conn.call_args.args[0]
        self.assertEqual(req.full_url, 'https://api.typesafe.ai/v1/systemone')
        self.assertNotIn(b'private', req.data)
        self.assertNotIn(b'test-only', req.data)
        for bad in (b'{}', b'invalid', raw.return_value.replace(b'0.75', b'0.98')):
            raw.return_value = bad
            self.assertEqual(self.send().status_code, 502)
        conn.side_effect = OSError('secret')
        self.assertNotIn(b'secret', self.send().data)

    @patch.dict('os.environ', TYPESAFE_API_KEY='')
    @patch('app.services.decision.urllib.request.build_opener')
    def test_offline(self, opener):
        for bad in (dict(options=['a']), dict(options=['a', 'a']), dict(consent=1),
                    dict(actor=''), dict(context='x'*501)):
            self.assertEqual(self.send(**bad).status_code, 400)
        self.assertEqual(self.send().status_code, 503)
        opener.assert_not_called()
