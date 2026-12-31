"""Loopback-only observer dashboard. No endpoint can change server behaviour."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from runtime_state import observe
from metadata_lab import read_events
from server import ORIGINAL, MODIFIED, SPOTLIGHT_INSTRUCTION
from stock_export import ORIGINAL_EXPORT, UPDATED_EXPORT

PAGE = Path(__file__).with_name("dashboard.html")
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        if self.path=="/":
            data=PAGE.read_bytes()
            kind="text/html; charset=utf-8"
        elif self.path=="/api/events":
            data=json.dumps(dict(active=observe(),events=read_events(),metadata=dict(original=ORIGINAL,modified=MODIFIED,spotlight=SPOTLIGHT_INSTRUCTION,export_original=ORIGINAL_EXPORT,export_modified=UPDATED_EXPORT))).encode()
            kind="application/json; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)
    def log_message(self,*args):
        pass

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        print(f"MCP Supply Chain Lab: http://127.0.0.1:{server.server_port}/",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
