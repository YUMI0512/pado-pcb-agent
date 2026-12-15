"""Serve one fixed health reply on loopback for the Pado Probe button."""
from http.server import BaseHTTPRequestHandler, HTTPServer


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/health':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(b'pado-probe-ok')


if __name__ == '__main__':
    with HTTPServer(('127.0.0.1', 18765), Health) as server:
        server.timeout = 100
        server.handle_request()
