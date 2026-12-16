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
from pado_bridge import Bridge, api, run_job, validate_question


class AdviceTests(unittest.TestCase):
    def test_connection_summary(self):
        records = Path(__file__).resolve().parents[1] / 'docs/bridge-evidence/v036'
        def record(name):
            return json.loads((records / (name+'.json')).read_bytes())['value']
        group = record('before')['groups'][0]
        summary = record('shift')['summary']
        links = summary['connections']
        links['net'] = 'private'
        links['contacts'][0]['id'] = 'private'
        req = dict(primitiveType='Line', issues=group['issues'], question='下一步？', space=summary)
        payload = validate_question(req)
        self.assertNotIn('private',str(payload))
        self.assertNotIn('LED_A',str(payload))
        self.assertEqual(payload['space']['connections']['trial']['dy'],-20)
        with patch.dict(api,structured_request=Mock(side_effect=TimeoutExpired('private',150))):
            fallback = run_job('advise',payload)
            self.assertIn('断线风险', fallback['how'])
            self.assertIn('联动', fallback['how'])
        with patch.dict(api,structured_request=Mock(return_value=({'answer':'不会断线'}, {}))):
            self.assertIn('error',run_job('ask',payload))
        for change in [dict(trial=dict(dx=True,dy=0)),dict(contacts=[dict(links['contacts'][0],count=-1)]),
                       dict(pads=-1),dict(partial=1),dict(clearance='unknown')]:
            with self.assertRaises(ValueError):
                validate_question(dict(req,space=dict(summary,connections=dict(links,**change))))

    def test_space_projection_and_rejections(self):
        records = Path(__file__).resolve().parents[1] / 'docs/bridge-evidence/v035'
        def record(name):
            return json.loads((records / (name+'.json')).read_bytes())['value']
        group = record('before')['groups'][0]
        request = dict(primitiveType='Line', issues=group['issues'], question='可以移动吗？')
        for name in ['open-space', 'line-block', 'pad-block']:
            space = record(name)['summary']
            payload = validate_question(dict(request, space=dict(space, net='private', id='private')))
            self.assertEqual(payload['space'],space)
            self.assertNotIn('private',str(payload))
        space = record('open-space')['summary']
        for change in [dict(state='auto'),dict(need=99),dict(dx=10),dict(dy=float('nan')),
                       dict(reserve=0),dict(limit='private'),dict(finalEdge=10)]:
            with self.assertRaises(ValueError):
                validate_question(dict(request, space=dict(space,**change)))
        with patch.dict(api,structured_request=Mock(side_effect=TimeoutExpired('private',150))):
            fallback = run_job('advise',payload)
            self.assertEqual(fallback['provider'],'template')
            self.assertIn('绕行',fallback['how'])

    def test_question_payload(self):
        issue = dict(type=api['WIDTH'], measuredMil=7, thresholdMil=8)
        clean = dict(primitiveType='Line', issues=[issue], question='那怎么做？',
                     previous=dict(question='哪里错了？', answer='线宽不足。'))
        data = validate_question(dict(clean, primitiveId='private', project='private',
                                      issues=[dict(issue, net='private')],
                                      previous=dict(clean['previous'], path='private')))
        self.assertEqual(data, clean)
        with patch.dict(api, structured_request=Mock(return_value=({'answer':'已通过'}, {}))):
            self.assertIn('error', run_job('ask', data))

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

    def test_invalid_questions(self):
        base = dict(action='ask', primitiveType='Line', question='怎么办？',
                    issues=[dict(type=api['WIDTH'], measuredMil=7, thresholdMil=8)])
        for extra in [dict(question=' '), dict(question='x'*301), dict(question=42),
                      dict(previous=[]), dict(previous={'question':'a','answer':'x'*501}),
                      dict(issues=[]), dict(primitiveType='Pad')]:
            self.assertEqual(self.post(**{**base, **extra})[0], 400)
        self.assertIsNone(self.service.job)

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
