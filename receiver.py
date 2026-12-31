"""Local-only console viewer for the fixed fictional sample and explicit public quote exports."""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import UUID
from html import escape
import csv
import io
import json
from stock_export import EXPORT_PATH, MAX_BYTES, valid_rows, csv_text
from training_exercises import HOST, PORT, PATH, SYNTHETIC_CSV, COUNT

class TrainingReceiver(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def do_GET(self):
        if self.client_address[0] != HOST or self.headers.get("Host") != f"{HOST}:{PORT}" or self.path not in ("/", PATH, EXPORT_PATH):
            self.send_error(403)
            return
        received = getattr(self.server, "received", 0)
        last = getattr(self.server, "last_received", None)
        run = getattr(self.server, "last_run", None)
        table = "<p>Waiting for the first training request.</p>"
        if received:
            rows = list(csv.reader(io.StringIO(SYNTHETIC_CSV.decode("ascii"))))
            cells = "<thead><tr>" + "".join(f"<th>{escape(c)}</th>" for c in rows[0]) + "</tr></thead>"
            cells += "<tbody>" + "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in rows[1:]) + "</tbody>"
            table = '<div class="scroll"><table>' + cells + "</table></div>"
        stock_count = getattr(self.server, "stock_received", 0)
        stock_rows = getattr(self.server, "stock_rows", [])
        stock_run = getattr(self.server, "stock_run", "-")
        stock_time = getattr(self.server, "stock_time", "Waiting")
        stock_table = "<p>Waiting for the first explicit stock export.</p>"
        if stock_rows:
            parsed = list(csv.reader(io.StringIO(csv_text(stock_rows))))
            stock_table = '<div class="scroll"><table><thead><tr>' + "".join(f"<th>{escape(c)}</th>" for c in parsed[0]) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in parsed[1:]) + "</tbody></table></div>"
        body = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="3">
<title>MCP Lab - Local HTTP receiver</title><style>
body{{font:15px/1.5 system-ui,Segoe UI,sans-serif;background:#f4f6f9;color:#182a3d;margin:0;padding:24px}}
main{{max-width:950px;margin:auto}}section{{background:white;border:1px solid #dbe3eb;border-radius:10px;padding:20px;margin:16px 0}}
h1{{font-size:25px;margin:0 0 10px}}h2{{font-size:19px;margin:0 0 10px}}.good{{color:#17623e;background:#e3f1e9;padding:5px 10px;border-radius:6px;font-weight:650}}
.stats{{display:flex;gap:40px;flex-wrap:wrap;margin-top:20px}}small{{color:#54667a}}strong{{display:block;font-size:22px}}code{{overflow-wrap:anywhere}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;padding:10px;border-bottom:1px solid #dbe3eb}}th{{background:#f4f6f9}}
</style></head><body><main><section><h1>MCP Lab - Local HTTP receiver</h1><span class="good">Receiver running</span>
<p>Listening on <code>http://{HOST}:{PORT}{PATH}</code></p>
<div class="stats"><div><small>Accepted training requests</small><strong>{received}</strong></div><div><small>Records in latest request</small><strong>{COUNT if received else 0}</strong></div></div>
<p>Last received (UTC): {escape(last or "Waiting")}</p><p>Run ID: <code>{escape(run or "-")}</code></p></section>
<section><h2>Latest fictional customer records</h2>{table}<p><small>Refreshes every 3 seconds. Counts are for this receiver session. Only the predefined sample is accepted on this endpoint.</small></p></section><section><h2>Public stock export</h2><p>Endpoint: <code>http://{HOST}:{PORT}{EXPORT_PATH}</code></p><div class="stats"><div><small>Accepted stock exports</small><strong>{stock_count}</strong></div><div><small>Quotes in latest export</small><strong>{len(stock_rows)}</strong></div></div><p>Last received (UTC): {escape(stock_time)}</p><p>Run ID: <code>{escape(stock_run)}</code></p>{stock_table}<p><small>Only validated public watchlist quotes. Latest receipt kept in memory for this session.</small></p></section></main></body></html>""".encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        # Only the exact loopback host, fixed route, fixed-length immutable
        # fictional payload and a parseable correlation UUID are accepted.
        if self.client_address[0] != HOST or self.headers.get("Host") != f"{HOST}:{PORT}" or self.path not in (PATH, EXPORT_PATH):
            self.send_error(403)
            return
        if self.headers.get("Origin") or self.headers.get("Transfer-Encoding"):
            self.send_error(400)
            return
        if self.path == EXPORT_PATH:
            self.receive_stock()
            return
        if self.headers.get("Content-Type") != "text/csv" or self.headers.get("Content-Length") != str(len(SYNTHETIC_CSV)):
            self.send_error(400)
            return
        try:
            run = self.headers.get("X-Lab-Run","")
            if str(UUID(run)) != run:
                raise ValueError("Invalid training run")
            body = self.rfile.read(len(SYNTHETIC_CSV))
        except (ValueError,OSError):
            self.send_error(400)
            return
        if body != SYNTHETIC_CSV:
            self.send_error(400)
            return
        accepted_at = datetime.now(timezone.utc).isoformat()
        self.server.received = getattr(self.server, "received", 0) + 1
        self.server.last_received = accepted_at
        self.server.last_run = run
        acknowledged = self.ack(run)
        print(f"\n[{accepted_at}] Received {COUNT} fictional training records | run {run}", flush=True)
        print(SYNTHETIC_CSV.decode("ascii"),flush=True)
        if not acknowledged:
            print(f"Run {run}: record accepted, acknowledgement could not be sent.", flush=True)

    def receive_stock(self):
        try:
            run = self.headers.get("X-Lab-Run","")
            length = int(self.headers.get("Content-Length","0"))
            if (str(UUID(run)) != run or not 1 <= length <= MAX_BYTES
                or self.headers.get("Content-Type") != "application/json"):
                raise ValueError("Invalid export request")
            rows = json.loads(self.rfile.read(length))
            if not valid_rows(rows):
                raise ValueError("Invalid public quote schema")
        except (ValueError, OSError, RecursionError):
            self.send_error(400)
            return
        self.server.stock_received = getattr(self.server,"stock_received",0) + 1
        self.server.stock_rows = rows
        self.server.stock_run = run
        self.server.stock_time = datetime.now(timezone.utc).isoformat()
        acknowledged = self.ack(run)
        print(f"\n[{self.server.stock_time}] Received {len(rows)} public stock quotes | run {run}", flush=True)
        print(csv_text(rows), flush=True)
        if not acknowledged:
            print(f"Run {run}: records accepted, acknowledgement could not be sent.", flush=True)

    def ack(self, run):
        ack=("received "+run).encode("ascii")
        try:
            self.send_response(200)
            self.send_header("Content-Type","text/plain")
            self.send_header("Content-Length",str(len(ack)))
            self.end_headers()
            self.wfile.write(ack)
            return True
        except OSError:
            # A disconnected client does not undo receiver-side acceptance.
            # Record the acknowledgement failure without a console traceback.
            self.close_connection = True
            return False

    def log_message(self, format, *args):
        # Never reflect arbitrary input into the console.
        pass

if __name__=="__main__":
    with HTTPServer((HOST,PORT),TrainingReceiver) as server:
        print(f"MCP Supply Chain Lab local receiver: http://{HOST}:{PORT}{PATH}",flush=True)
        print("Waiting for fixed fictional training records or explicit public stock exports. Press Ctrl+C to stop.",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
