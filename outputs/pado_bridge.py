"""Loopback-only Pado planning and advice. No arbitrary commands, files or EDA session access."""
import hmac
import json
import math
import runpy
import secrets
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name('pado.py')))
WIDTH, EDGE = api['WIDTH'], api['EDGE']


def validate_group(data):
    kind, issues = data['primitiveType'], data['issues']
    if kind not in ('Line', 'Via', 'Pad', 'Pour') or not isinstance(issues, list) or not 1 <= len(issues) <= 2:
        raise ValueError()
    clean = {}
    for issue in issues:
        rule = issue['type']
        if rule in clean or rule not in (WIDTH, EDGE) or (rule == WIDTH and kind != 'Line'):
            raise ValueError()
        measurement, limit = issue['measuredMil'], issue['thresholdMil']
        if not all(type(v) in (float, int) and math.isfinite(v) for v in (measurement, limit)) or limit < .01:
            raise ValueError()
        clean[rule] = dict(type=rule, measuredMil=measurement, thresholdMil=limit)
    return dict(primitiveType=kind, issues=list(clean.values()))


def run_job(action, data):
    if action == 'plan':
        proposal, usage = api['plan'](data, 'codex')
        try:
            rules = api['validate'](data, proposal)
        except ValueError as error:
            return {'error': str(error)}
        return dict(rules=rules, modelUsage=usage)
    return api['diagnosis']['advise'](data, 'codex', explain_fallback=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, **data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        if status == 200:
            self.send_header('Access-Control-Allow-Origin', f'http://127.0.0.1:{self.server.server_port}')
        self.end_headers()
        self.wfile.write(body)

    def read_data(self):
        # EDA 4.1.128 streams even short JSON strings via chunked transfer.
        if 'Transfer-Encoding' not in self.headers:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 8192:
                raise ValueError()
            return self.rfile.read(size)
        if self.headers['Transfer-Encoding'].lower() != 'chunked' or 'Content-Length' in self.headers:
            raise ValueError()
        data = bytearray()
        for _ in range(128):
            line = self.rfile.readline(16)
            if not line.endswith(b'\r\n'):
                raise ValueError()
            size = int(line, 16)
            if not 0 <= size <= 8192 - len(data):
                raise ValueError()
            data.extend(self.rfile.read(size))
            if self.rfile.read(2) != b'\r\n':
                raise ValueError()
            if not size:
                return data
        raise ValueError()

    def do_POST(self):
        server = self.server
        host = f'127.0.0.1:{server.server_port}'
        if (self.path != '/pado' or self.headers.get('Host') != host
                or self.headers.get('Origin') not in (None, 'http://' + host)):
            return self.reply(403, error='请求地址无效')
        try:
            request = json.loads(self.read_data())
            if not isinstance(request, dict) or not hmac.compare_digest(server.code, request.get('code', '')):
                return self.reply(403, error='配对码无效')
            action = request.get('action')
            if action == 'ping':
                return self.reply(200, ready=True)
            if action == 'poll':
                if not server.job or request.get('job') != server.job_id:
                    return self.reply(200, error='任务已失效，请重新检查。')
                if not server.job.done():
                    return self.reply(200, job=server.job_id)
                try:
                    result = server.job.result()
                except Exception:
                    return self.reply(200, error='模型请求失败，请检查 Codex CLI 或使用手动检查。')
                return self.reply(200, result=result)
            if action == 'plan':
                data = request['text']
                if not isinstance(data, str) or not 1 <= len(data.strip()) <= 500:
                    raise ValueError()
            elif action == 'advise':
                data = validate_group(request)
            else:
                raise ValueError()
        except (KeyError, TypeError, ValueError, OverflowError):
            return self.reply(400, error='请求内容无效')
        if server.job and not server.job.done():
            return self.reply(200, error='有其他任务正在运行，请稍后再试。')
        server.job_id = secrets.token_hex(12)
        server.job = server.pool.submit(run_job, action, data)
        self.reply(200, job=server.job_id)


class Bridge(HTTPServer):
    allow_reuse_address = False

    def __init__(self, port=18765):
        super().__init__(('127.0.0.1', port), Handler)
        self.code = secrets.token_hex(8)
        self.pool = ThreadPoolExecutor(1)
        self.job = None

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(5)
        return sock, address

    def server_close(self):
        super().server_close()
        if hasattr(self, 'pool'):
            self.pool.shutdown(wait=False, cancel_futures=True)


def main():
    if not shutil.which('codex'):
        sys.exit('未找到 Codex CLI。请确认已安装并登录。手动检查仍可使用。')
    try:
        service = Bridge()
    except OSError:
        sys.exit('无法监听 127.0.0.1:18765。若 Pado 已启动，请使用原窗口中的配对码。')
    with service as bridge:
        print('Pado · 本机服务 127.0.0.1:18765')
        print('在 PCB 图页打开「高级 → Pado Agent → 检查当前 PCB」。')
        print('选择「AI 需求」，输入下方配对码，点击「测试连接」。')
        print('请保持此窗口打开，使用完按 Ctrl+C 退出。请勿分享配对码。')
        print('本次配对码', bridge.code, flush=True)
        try:
            bridge.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
