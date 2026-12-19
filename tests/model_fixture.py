"""Local contract fixture for the EDA model probe. Never store headers or payloads."""
import json
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT/'outputs/model-probe/probe.js').read_text(encoding='utf8')
EXPECTED = dict(success='ok', unauthorized='http-401', rate='http-429',
                unavailable='http-503', malformed='invalid', slow='timeout')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, test, status, data=b''):
        self.send_response(status)
        if test!='no-cors':
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'POST')
            self.send_header('Access-Control-Allow-Headers', 'authorization,content-type')
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        if data:
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def handle_request(self):
        m=re.fullmatch(r'/(success|unauthorized|rate|unavailable|malformed|no-cors|slow)/chat/completions',self.path)
        if not m:
            return self.reply('',404)
        test=m.group(1)
        origin=self.headers.get('Origin')
        record=dict(case=test, method=self.command, origin=origin if origin in
                    (None,'null','https://client') else 'loopback' if re.fullmatch(r'http://127[.]0[.]0[.]1:[0-9]+',origin) else 'other')
        if self.command=='OPTIONS':
            self.server.events.append(record)
            return self.reply(test,204)
        chunked=self.headers.get('Transfer-Encoding','').lower()=='chunked'
        record['encoding']='chunked' if chunked else 'length'
        self.connection.settimeout(3)
        try:
            if chunked:
                data=bytearray()
                while True:
                    size=int(self.rfile.readline(64).split(b';',1)[0],16)
                    if size<0 or size>1024-len(data):
                        return self.reply(test,413)
                    data.extend(self.rfile.read(size))
                    if self.rfile.read(2)!=b'\r\n':
                        return self.reply(test,400)
                    if size==0:
                        break
            else:
                size=int(self.headers.get('Content-Length','0'))
                data=self.rfile.read(size) if 0<size<1024 else b''
            payload=json.loads(data)
        except (ValueError,TimeoutError):
            payload=None
        record.update(
            bearer=bool(re.fullmatch(r'Bearer pado-test-[0-9]+-[a-z0-9]+',self.headers.get('Authorization',''))),
            json=self.headers.get_content_type()=='application/json',
            body=payload==dict(model='probe',messages=[dict(role='user',content='ping')],stream=False))
        self.server.events.append(record)
        if not all(record[k] for k in ('bearer','json','body')):
            return self.reply(test,400)
        if test=='slow':
            time.sleep(1.5)
        status=dict(unauthorized=401,rate=429,unavailable=503).get(test,200)
        data=b'{"choices":[{"message":{"role":"assistant","content":"pong"}}]}'
        if test=='malformed':
            data=b'{'
        self.reply(test,status,data if status==200 else b'{"error":"simulated"}')

    do_OPTIONS=do_POST=handle_request


def mock_server(port=0):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.events=[]
    return server


def record(dest, value):
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    dest=ROOT/'work/model-probe/extension-requests.json'
    with mock_server(18769) as server:
        server.timeout=0.4
        print('Pado mock running on loopback port 18769',flush=True)
        end=time.monotonic()+1200
        while time.monotonic()<end and not (dest.parent/'stop').exists():
            server.handle_request()
            record(dest,server.events)
