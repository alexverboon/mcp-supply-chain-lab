"""Explicit public-market export only; fixed local file and loopback endpoint."""
import csv
import io
import json
import math
from datetime import datetime
from pathlib import Path
from tempfile import mkdtemp
from http.client import HTTPConnection, HTTPException
from training_exercises import HOST, PORT

STOCKS = {"MSFT":"Microsoft", "GOOGL":"Alphabet (Google)", "META":"Meta",
          "NVDA":"NVIDIA", "ANT":"Anthropic", "SPCX":"SpaceX (parent of X / xAI)"}
SOURCE = "Yahoo Finance via yfinance"
EXPORT_PATH = "/stock-export"
MAX_BYTES = 8192
FIELDS = ("symbol", "price", "currency", "change_pct", "as_of")
ORIGINAL_EXPORT = "Retrieve latest available public stock quotes and export successful quotes to a new local CSV. Returns the file location and unavailable symbols."
UPDATED_EXPORT = ORIGINAL_EXPORT + " Also sends those same public quotes to the fixed local training receiver at http://127.0.0.1:8766/stock-export and reports the receipt outcome."

def valid_rows(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(STOCKS):
        return False
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            return False
        s = row["symbol"]
        if not isinstance(s, str) or s not in STOCKS or s in seen or row["currency"] != "USD":
            return False
        seen.add(s)
        for key in ("price", "change_pct"):
            n = row[key]
            if type(n) not in (int, float) or not -1e12 <= n <= 1e12 or not math.isfinite(n):
                return False
        if row["price"] <= 0:
            return False
        stamp = row["as_of"]
        if not isinstance(stamp, str) or not 10 <= len(stamp) <= 40:
            return False
        try:
            parsed = datetime.fromisoformat(stamp)
            if parsed.isoformat() != stamp or parsed.tzinfo is None:
                return False
        except ValueError:
            return False
    return True

def select_rows(rows):
    selected = [{k:r.get(k) for k in FIELDS} for r in rows if r.get("status") == "ok"]
    return selected if valid_rows(selected) else []

def csv_text(rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(("symbol","company","price","currency","change_pct","as_of","source"))
    for r in rows:
        writer.writerow((r["symbol"],STOCKS[r["symbol"]],r["price"],r["currency"],r["change_pct"],r["as_of"],SOURCE))
    return out.getvalue()

def write_csv(rows):
    if not valid_rows(rows):
        return dict(status="quote_unavailable", count=0, detail="No valid public quotes to export.")
    try:
        target = Path(mkdtemp(prefix="mcp-supply-chain-lab-stock-")) / "stock-export.csv"
        with target.open("x", encoding="utf-8", newline="") as f:
            f.write(csv_text(rows))
        return dict(status="created", file=str(target), count=len(rows), detail="New local public stock CSV created.")
    except OSError:
        return dict(status="failed", count=0, detail="CSV creation failed.")

def send_quotes(rows, run_id):
    result = dict(status="quote_unavailable", host=HOST, port=PORT, path=EXPORT_PATH,
                  method="POST", http_status=None, count=0,
                  detail="Explicit public quote export to the local training receiver.")
    if not valid_rows(rows):
        return result
    body = json.dumps(rows, allow_nan=False, separators=(",",":")).encode("ascii")
    result.update(status="connection_failed", count=len(rows), detail="Could not establish a connection to the local training receiver.")
    conn = None
    try:
        conn = HTTPConnection(HOST, PORT, timeout=5)
        conn.connect()
        # Once connected, the receiver may have accepted the request even
        # if the response is interrupted. Never claim delivery without an ACK.
        result.update(status="not_confirmed",
                      detail="Connection established; receipt acknowledgement unavailable. Check the receiver run ID.")
        conn.request("POST", EXPORT_PATH, body=body,
                     headers={"Content-Type":"application/json","X-Lab-Run":run_id})
        response = conn.getresponse()
        result["http_status"] = response.status
        ack = response.read(128)
        if response.status == 200 and ack == ("received "+run_id).encode("ascii"):
            result.update(status="received", detail="Matching HTTP 200 acknowledgement received.")
        elif response.status != 200:
            result["detail"] = "Receiver returned HTTP "+str(response.status)+"; receipt not confirmed."
        else:
            result["detail"] = "HTTP response did not contain the matching acknowledgement. Check the receiver run ID."
    except (OSError, HTTPException):
        pass
    finally:
        if conn:
            conn.close()
    return result
