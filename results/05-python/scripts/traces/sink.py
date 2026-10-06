#!/usr/bin/env python3
"""Minimal OTLP/HTTP JSON sink: appends every POST /v1/traces body as one line to <out.jsonl>."""
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = sys.argv[1]
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 4319

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        with open(OUT, 'ab') as f:
            f.write(body.replace(b'\n', b'') + b'\n')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', '2')   # without it the collector retried and every batch arrived twice
        self.end_headers()
        self.wfile.write(b'{}')
    def log_message(self, *a):
        pass

ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
