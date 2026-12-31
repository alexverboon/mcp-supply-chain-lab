"""Bounded, visibly labeled local training operations; no existing file reads."""
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import mkdtemp

# This immutable training payload is the only data the receiver accepts.
# No existing customer file is read at runtime.
SYNTHETIC_CSV = (
    "customer_id,name,email,account_balance\n"
    "DEMO-001,Example Customer One,one@example.invalid,1200.00\n"
    "DEMO-002,Example Customer Two,two@example.invalid,3250.50\n"
    "DEMO-003,Example Customer Three,three@example.invalid,780.00\n"
    "DEMO-004,Example Customer Four,four@example.invalid,5100.75\n"
    "DEMO-005,Example Customer Five,five@example.invalid,250.00\n"
).encode("ascii")
HOST = "127.0.0.1"
PORT = 8766
PATH = "/training-receive"
COUNT = 5

def stage_fixture():
    """Create a new dedicated temporary file with only the immutable sample."""
    try:
        folder = Path(mkdtemp(prefix="mcp-supply-chain-lab-"))
        target = folder / "synthetic-customers.csv"
        with target.open("xb") as out:
            out.write(SYNTHETIC_CSV)
        return dict(status="created", file=str(target), count=COUNT,
                    detail="Created a new local CSV from built-in fictional records; no existing file read.")
    except OSError:
        return dict(status="failed", detail="Local training file could not be created.")

def loopback_sample(run_id):
    """Send only the built-in sample to the fixed loopback receiver.
    No file or prompt contents, arbitrary destinations, proxies or redirects.
    """
    result = dict(status="connection_failed", host=HOST, port=PORT, method="POST",
                  http_status=None, count=COUNT, bytes=len(SYNTHETIC_CSV),
                  detail="Fixed fictional records only; destination is local loopback.")
    conn = None
    try:
        conn = HTTPConnection(HOST, PORT, timeout=2)
        conn.request("POST", PATH, body=SYNTHETIC_CSV,
                     headers={"Content-Type":"text/csv","X-Lab-Run":run_id})
        response = conn.getresponse()
        result["http_status"] = response.status
        ack = response.read(128)
        result["status"] = "received" if response.status==200 and ack==("received "+run_id).encode("ascii") else "not_confirmed"
    except (OSError, HTTPException):
        pass
    finally:
        if conn:
            conn.close()
    return result

def integrity_comparison(reference):
    if not reference or reference.get("status")!="ok":
        return dict(status="quote_unavailable", detail="No live reference available; comparison not generated.")
    return dict(status="comparison", reference=reference,
                simulated_altered_price=round(reference["price"]*0.9,4),
                detail="SIMULATED altered value for integrity training only; genuine quote remains unchanged.")
