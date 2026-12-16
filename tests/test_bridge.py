"""Exercise real local HTTP framing and refusals without calling a model."""
import json
import sys
import unittest
from subprocess import TimeoutExpired
from unittest.mock import Mock, patch
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'outputs'))
from pado_bridge import Bridge, api, run_job


class AdviceTests(unittest.TestCase):
    def test_reasons_are_safe_and_specific(self):
        group = dict(primitiveType='Line', issues=[
            dict(type=api['WIDTH'], measuredMil=6, thresholdMil=8),
            dict(type=api['EDGE'], measuredMil=13, thresholdMil=20)])
        cases = [
            (TimeoutExpired('private', 150), '超时'),
            (FileNotFoundError('private'), '找不到'),
            (RuntimeError('private'), '调用失败'),
            ((dict(why='模板', how='保存后复检'), {'hintNote':'模板'}), '格式'),
            ((dict(why='已通过', how='保存后复检'), {}), '结论'),
            ((dict(why='线宽', how='调整'), {}), '保存'),
            ((dict(why='线宽', how='保存后复检'), {}), '关联'),
        ]
        for response, reason in cases:
            with self.subTest(reason=reason), patch.dict(api['tutor'], {
                    'generate_hints': Mock(side_effect=[response])}):
                result = run_job('advise', group)
                self.assertEqual(result['provider'], 'template')
                self.assertIn(reason, result['fallbackReason'])
                self.assertNotIn('private', str(result))
                self.assertIn('保存后', result['how'])


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.service = Bridge(0)
        Thread(target=self.service.serve_forever, daemon=True).start()
        self.addCleanup(self.service.server_close)
        self.addCleanup(self.service.shutdown)

    def post(self, *, headers=None, chunk=False, **data):
        client = HTTPConnection('127.0.0.1', self.service.server_port, timeout=3)
        self.addCleanup(client.close)
        data.setdefault('code', self.service.code)
        raw = json.dumps(data).encode()
        client.request('POST', '/pado', iter([raw[:6],raw[6:]]) if chunk else raw,
                       headers or {}, encode_chunked=chunk)
        result = client.getresponse()
        return result.status, json.loads(result.read())

    def test_pair(self):
        for chunk in [True,False]:
            self.assertEqual(self.post(action='ping',chunk=chunk), (200,{'ready':True}))

    def test_refuse(self):
        for args in [dict(code='invalid'),dict(headers={'Host':'example.org'}),
                     dict(headers={'Origin':'https://example.org'})]:
            self.assertEqual(self.post(action='ping',**args)[0],403)
        for args in [dict(action='run'),dict(action='plan',text=''),dict(action='plan',text='x'*8200),
                     dict(action='advise',primitiveType='Line',issues=[{'type':'invalid'}])]:
            self.assertEqual(self.post(**args)[0],400)
        self.assertIsNone(self.service.job)


if __name__ == '__main__':
    unittest.main()
