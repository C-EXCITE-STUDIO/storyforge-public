import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import offline_fixture
from app import create_app
from app.services import longform as lf


class LongformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def post(self, **kw):
        body = dict(stage='write', brief='scene', minimum=300, required=['舊鐘'], consent=True)
        return self.client.post('/api/editor/longform', json={**body, **kw})

    @patch.object(lf, 'OpenAI')
    def test_gate(self, api):
        self.assertEqual(self.post(consent=False).status_code, 400)
        self.assertEqual(self.post(minimum=True).status_code, 400)
        with patch.object(lf.Config, 'LLM_MODEL_NAME', 'other'):
            self.assertEqual(self.post().status_code, 503)
        api.assert_not_called()

    @patch.object(lf.Config, 'LLM_MODEL_NAME', lf.MODEL)
    @patch.object(lf.Config, 'LLM_API_KEY', 'fixture')
    @patch.object(lf, 'OpenAI')
    def test_quality(self, api):
        call = api.return_value.__enter__.return_value.chat.completions.create
        msg = NS(content='')
        resp = NS(model=lf.MODEL, choices=[NS(message=msg, finish_reason='stop')])
        call.return_value = resp
        prose = '我把舊鐘交給值班員。' * 50
        msg.content = json.dumps(dict(title='回家', beat='交接', text=prose), ensure_ascii=False)
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(call.call_args.kwargs['model'], lf.MODEL)
        self.assertEqual(self.post(required=['缺失']).status_code, 422)
        self.assertEqual(self.post(minimum=2000).status_code, 422)
        msg.content = msg.content.replace('。', '。\n')
        self.assertEqual(self.post().status_code, 200)
        resp.model = 'other'
        self.assertEqual(self.post().status_code, 502)
        resp.model = lf.MODEL
        msg.content = json.dumps(dict(scores=[3, 4, 5], quote=prose[:9], note='ok'))
        self.assertEqual(self.post(stage='review', text=prose).status_code, 200)
        self.assertEqual(self.post(stage='review', text='other').status_code, 422)
        resp.choices[0].finish_reason = 'length'
        self.assertEqual(self.post().status_code, 502)
