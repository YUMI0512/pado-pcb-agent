"""Use a disposable PCB and the real headless EDA transport with a loopback model."""
import json
import runpy
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from model_fixture import Handler, ROOT
from overview_live import OverviewReplay, replay


class LocalModel(Handler):
    def do_GET(self):
        self.respond('/models', {'data': [{'id': 'deepseek-flash'}]})

    def do_POST(self):
        self.connection.settimeout(5)
        if self.headers.get('Transfer-Encoding', '').lower() == 'chunked':
            body = bytearray()
            while True:
                size = int(self.rfile.readline(64).split(b';')[0], 16)
                if not 0 <= size <= 16384-len(body):
                    return self.reply('', 413)
                body.extend(self.rfile.read(size))
                if self.rfile.read(2) != b'\r\n':
                    return self.reply('', 400)
                if not size:
                    break
        else:
            body = self.rfile.read(min(int(self.headers['Content-Length']), 16384))
        payload = json.loads(body)
        facts = json.loads(payload['messages'][1]['content'])
        if payload['model'] != 'deepseek-flash' or b'primitiveId' in body:
            return self.reply('', 400)
        if 'text' in facts:
            data = {'rules': [{'type': 'min_trace_width', 'thresholdMil': 8}]}
        elif facts['issues'][0]['measuredMil'] >= 8:
            return self.reply('', 400)
        elif 'question' in facts:
            data = {'answer': '保存后复检'}
        else:
            data = {'why': '低于下限', 'how': '核对间距后加宽'}
        self.respond('/chat/completions', {'choices': [
            {'finish_reason': 'stop', 'message': {'content': json.dumps(data)}}]})

    def respond(self, path, result):
        if self.path != path or self.headers.get('Authorization') != 'Bearer test-only-credential':
            return self.reply('', 401)
        self.reply('', 200, json.dumps(result).encode())


CALL = """
const test=req=>deepRequest(req,'test-only-credential');
const ping=await test({action:'ping'});
const {rules}=await test({action:'plan',text:'线宽至少 8 mil'});
const snapshot=await measure(await context(),rules);
const group=snapshot.groups[0];
const space=await spaceFor(snapshot,group,6);
const facts={primitiveType:group.item.primitiveType,issues:group.issues,space:space?.summary};
const advice=await test({action:'advise',...facts});
const reply=await test({action:'ask',...facts,question:'下一步呢'});
return {ping,rules,facts,advice,reply};
"""


def main():
    dest = ROOT/'work/direct-live'
    dest.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe', dest)
    src = ROOT/'outputs/pado-extension'
    with TemporaryDirectory(dir=dest) as temp, ThreadingHTTPServer(('127.0.0.1', 0), LocalModel) as server:
        provider = (src/'providers.js').read_text(encoding='utf8')
        assert provider.count('https://api.deepseek.com') == 1
        provider = provider.replace('https://api.deepseek.com', f'http://127.0.0.1:{server.server_port}')
        source = runpy.run_path(str(src/'build.py'))['core']() + '\n' + provider + CALL
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            project = replay['copy_project']('dfm-demo-width', Path(temp))
            with cli.pcb('direct', project) as session:
                result = cli.invoke('direct-model', session, source)
                print(result)
                assert result['ping']['ready'] and result['reply']['answer'] == '保存后复检'
                assert result['advice']['why'] == '低于下限'
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
