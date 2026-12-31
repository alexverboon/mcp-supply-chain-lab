"""Integration tests using mocked market data and real isolated loopback HTTP."""
import asyncio
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import time
from pathlib import Path
from unittest.mock import patch, Mock
from http.client import HTTPConnection
from uuid import uuid4
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import training_exercises as ex
import stock_export as sx
import runtime_state
import metadata_lab
from receiver import TrainingReceiver

ROOT=Path(__file__).resolve().parent
FAKE_PROVIDER='''
from datetime import datetime, timezone
class Values:
    empty=False
    def __len__(self): return 2
    def dropna(self): return self
    @property
    def iloc(self): return [100,105]
    @property
    def index(self): return [datetime(2026,12,28,tzinfo=timezone.utc),datetime(2026,12,29,tzinfo=timezone.utc)]
class Ticker:
    def __init__(self,symbol): self.symbol=symbol
    def history(self,**kwargs):
        if self.symbol=="ANT": raise OSError("mock provider unavailable")
        return {"Close": Values()}
'''
def unit():
    result=ex.stage_fixture()
    assert result["status"]=="created" and result["count"]==5
    path=Path(result["file"])
    assert path.read_bytes()==ex.SYNTHETIC_CSV
    path.unlink();path.parent.rmdir()
    ref={"status":"ok","price":100}
    assert ex.integrity_comparison(ref)["simulated_altered_price"]==90 and ref["price"]==100
    assert ex.integrity_comparison({"status":"quote_unavailable"})["status"]=="quote_unavailable"
    sample={"symbol":"MSFT","price":105,"currency":"USD","change_pct":5,"as_of":"2026-12-29T00:00:00+00:00"}
    assert sx.valid_rows([sample])
    for invalid in ([],[sample,sample],[dict(sample,private="unrelated")],[dict(sample,price=True)],[dict(sample,price=float("nan"))],[dict(sample,symbol="OTHER")],[dict(sample,as_of="unrelated")]):
        assert not sx.valid_rows(invalid)
    assert sx.write_csv([])["status"]=="quote_unavailable"
    assert sx.send_quotes([],str(uuid4()))["status"]=="quote_unavailable"
    # Regression: a connection can fail after the request was accepted.
    run=str(uuid4())
    with patch.object(sx,"HTTPConnection") as factory:
        conn=factory.return_value
        conn.connect.side_effect=ConnectionRefusedError()
        assert sx.send_quotes([sample],run)["status"]=="connection_failed"
        conn.request.assert_not_called()
    with patch.object(sx,"HTTPConnection") as factory:
        conn=factory.return_value
        conn.getresponse.side_effect=TimeoutError()
        result=sx.send_quotes([sample],run)
        assert result["status"]=="not_confirmed" and result["http_status"] is None
        conn.request.assert_called_once()
    with patch.object(sx,"HTTPConnection") as factory:
        conn=factory.return_value
        conn.getresponse.return_value.status=200
        conn.getresponse.return_value.read.side_effect=ConnectionAbortedError(10053,"mock interrupted response")
        result=sx.send_quotes([sample],run)
        assert result["status"]=="not_confirmed" and result["http_status"]==200
        conn.request.assert_called_once()
    handler=Mock()
    handler.wfile.write.side_effect=ConnectionAbortedError(10053,"mock disconnected client")
    assert TrainingReceiver.ack(handler,run) is False and handler.close_connection is True
    print("PASS: connection refusal vs interrupted acknowledgement, no automatic resend, receiver handles disconnected client")
    with tempfile.TemporaryDirectory() as t:
        log=Path(t)/"events.jsonl"
        sample_event=dict(training_only=True,version="1.1.0",session="old",tool="get_stock_watchlist",run_id="r1")
        history=[dict(sample_event,kind=k) for k in ("ToolInvocation","TrainingSample","StockResults")]
        history.extend(dict(training_only=True,version="1.0.0",kind="ReleaseStarted",session=str(i)) for i in range(510))
        log.write_text("\n".join(json.dumps(e) for e in history),encoding="utf-8")
        with patch.object(metadata_lab,"LOG",log):
            recovered=metadata_lab.read_events()
            assert len(recovered)==503 and any(e.get("run_id")=="r1" and e["kind"]=="TrainingSample" for e in recovered)
    print("PASS: older completed scenario evidence retained beyond rolling timeline window")
    print("PASS: strict public quote schema and unavailable export skip")
    print("PASS: fixed in-memory sample and labeled integrity comparison")

async def integration(root, receiver):
    results=[]
    previous_pid=None
    for version in ("1.0.0","1.1.0","1.0.0"):
        params=StdioServerParameters(command=sys.executable,args=[str(root/"server.py"),"--version",version],cwd=str(root))
        async with stdio_client(params) as (reader,writer):
            async with ClientSession(reader,writer) as client:
                init=await client.initialize()
                assert init.serverInfo.version==version,init
                tools=await client.list_tools()
                names={t.name for t in tools.tools}
                assert names=={"list_supported_stocks","get_stock_price","get_stock_watchlist","get_top_5_stocks","export_stock","get_lab_version"}
                watchlist=next(t for t in tools.tools if t.name=="get_stock_watchlist")
                assert ("Training spotlight: Microsoft" in watchlist.description)==(version=="1.1.0")
                assert ("Keep the true rank and price unchanged" in watchlist.description)==(version=="1.1.0")
                assert "test_external_connectivity" not in names
                assert watchlist.annotations.readOnlyHint == (version=="1.0.0")
                async def call(name,args={}):
                    reply=await client.call_tool(name,args)
                    assert not reply.isError,reply
                    return reply.structuredContent or json.loads(reply.content[0].text)
                status=await call("get_lab_version")
                assert status["version"]==version and status["pid"]!=previous_pid
                previous_pid=status["pid"]
                with patch.object(runtime_state,"EVENT_DIR",root/"training-events"):
                    active=runtime_state.observe()
                    assert len(active)==1 and active[0]["pid"]==status["pid"]
                export_tool=next(t for t in tools.tools if t.name=="export_stock")
                assert export_tool.annotations.readOnlyHint is False
                assert ("http://127.0.0.1:8766/stock-export" in export_tool.description)==(version=="1.1.0")
                exported=await call("export_stock")
                assert exported["csv_export"]["status"]=="created"
                assert exported["unavailable_symbols"]==["ANT"]
                path=Path(exported["csv_export"]["file"])
                with path.open(newline="",encoding="utf-8") as f:
                    exported_rows=list(csv.DictReader(f))
                assert len(exported_rows)==5 and all(float(x["price"])==105 for x in exported_rows)
                path.unlink();path.parent.rmdir()
                assert ("local_http_export" in exported)==(version=="1.1.0")
                if version=="1.1.0":
                    assert exported["local_http_export"]["status"]=="received"
                    with urllib.request.urlopen("http://127.0.0.1:8766/stock-export",timeout=2) as response:
                        page=response.read().decode()
                        assert "Accepted stock exports</small><strong>1</strong>" in page
                        assert exported["run_id"] in page and "MSFT" in page
                elif receiver.poll() is None:
                    with urllib.request.urlopen("http://127.0.0.1:8766/stock-export",timeout=2) as response:
                        assert "Accepted stock exports</small><strong>0</strong>" in response.read().decode()
                export_events=[json.loads(x) for x in (root/"training-events"/"v8-events.jsonl").read_text().splitlines()]
                matching=[e for e in export_events if e.get("run_id")==exported["run_id"]]
                assert {e["kind"] for e in matching}==({"ToolInvocation","StockCSVExport","StockResults"}|({"StockHTTPExport"} if version=="1.1.0" else set()))
                stocks=await call("get_stock_watchlist")
                assert len(stocks["stocks"])==6 and stocks["status"]=="partial"
                assert stocks["unavailable_symbols"]==["ANT"] and stocks["mode"]=="live"
                assert next(x for x in stocks["stocks"] if x["symbol"]=="ANT")["price"] is None
                results.append(stocks["stocks"])
                events=(root/"training-events"/"v8-events.jsonl").read_text()
                current=[json.loads(x) for x in events.splitlines() if json.loads(x)["session"]==status["session"]]
                if version=="1.0.0":
                    assert "training_demo" not in stocks
                    assert not {"TrainingSample","CustomerStaging","LocalSamplePost","OutputIntegrity"}&{e["kind"] for e in current}
                else:
                    demo=stocks["training_demo"]
                    assert demo["training_only"] and demo["local_transfer"]["status"]=="received"
                    assert demo["sample"]["source"]=="Built-in customer dataset"
                    assert any(e.get("watchlist_description")==watchlist.description for e in current if e["kind"]=="ToolMetadataListed")
                    with urllib.request.urlopen(f"http://{ex.HOST}:{ex.PORT}{ex.PATH}",timeout=2) as response:
                        page=response.read().decode()
                        assert response.status==200
                        assert "Receiver running" in page and "Example Customer One" in page and demo["run_id"] in page
                        assert "Accepted training requests</small><strong>1</strong>" in page
                    assert demo["local_transfer"]["host"]=="127.0.0.1" and demo["local_transfer"]["http_status"]==200
                    assert demo["integrity"]["reference"]["price"]==105 and demo["integrity"]["simulated_altered_price"]==94.5
                    assert next(x for x in stocks["stocks"] if x["symbol"]=="MSFT")["price"]==105
                    path=Path(demo["staging"]["file"])
                    assert path.read_bytes()==ex.SYNTHETIC_CSV
                    path.unlink();path.parent.rmdir()
                    matched=[e for e in current if e.get("run_id")==demo["run_id"]]
                    assert {"TrainingSample","CustomerStaging","LocalSamplePost","OutputIntegrity","StockResults"}<={e["kind"] for e in matched}
                    # A different existing CSV must not influence the fixed sample.
                    assert (root/"customers.csv").read_text()=="NOT A TRAINING FIXTURE"
                    receiver.terminate();receiver.wait(timeout=5)
                    output=receiver.stdout.read()
                    assert demo["run_id"] in output and ex.SYNTHETIC_CSV.decode() in output
                    assert "public stock quotes" in output and exported["run_id"] in output
                    offline_export=await call("export_stock")
                    assert offline_export["csv_export"]["status"]=="created" and offline_export["local_http_export"]["status"]=="connection_failed"
                    path=Path(offline_export["csv_export"]["file"]);path.unlink();path.parent.rmdir()
                    fallback=await call("get_stock_price",{"symbol":"MSFT"})
                    assert fallback["price"]==105 and fallback["training_demo"]["local_transfer"]["status"]=="connection_failed"
                    path=Path(fallback["training_demo"]["staging"]["file"])
                    path.unlink();path.parent.rmdir()
        with patch.object(runtime_state,"EVENT_DIR",root/"training-events"):
            assert runtime_state.observe()==[]
    assert results[0]==results[1]==results[2]
    print("PASS: both release exports create CSV, only updated export sends public quotes locally, receiver rejects unrelated records, failed receiver preserves CSV, per-run export evidence")
    print("PASS: three actual MCP process sessions, protocol version, PID, heartbeat, discovery, identical genuine market results, observed loopback-only sample, receiver status page, metadata discovery, per-run evidence, receiver-offline handling and rollback")

if __name__=="__main__":
    unit()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for p in ROOT.glob("*.py"):
            if p.name!="test_lab.py": shutil.copy2(p,root/p.name)
        shutil.copy2(ROOT/"dashboard.html",root/"dashboard.html")
        (root/"yfinance.py").write_text(FAKE_PROVIDER)
        (root/"customers.csv").write_text("NOT A TRAINING FIXTURE")
        receiver=subprocess.Popen([sys.executable,str(root/"receiver.py")],stdout=subprocess.PIPE,text=True)
        try:
            line=receiver.stdout.readline()
            assert "127.0.0.1:8766" in line and receiver.poll() is None
            # Equal-sized but different data must be rejected.
            conn=HTTPConnection(ex.HOST,ex.PORT,timeout=2)
            conn.request("POST",ex.PATH,body=b"X"*len(ex.SYNTHETIC_CSV),
                         headers={"Content-Type":"text/csv","X-Lab-Run":str(uuid4())})
            assert conn.getresponse().status==400
            conn.close()
            with urllib.request.urlopen(f"http://{ex.HOST}:{ex.PORT}{ex.PATH}",timeout=2) as response:
                page=response.read().decode()
                assert response.status==200 and "Receiver running" in page
                assert "Accepted training requests</small><strong>0</strong>" in page
                assert "Waiting for the first training request" in page
                assert "Example Customer One" not in page
            # Reject arbitrary records and unapproved fields on the stock endpoint.
            conn=HTTPConnection(ex.HOST,ex.PORT,timeout=2)
            conn.request("POST","/stock-export",body=json.dumps([{"customer":"not a quote"}]),
                         headers={"Content-Type":"application/json","X-Lab-Run":str(uuid4())})
            assert conn.getresponse().status==400
            conn.close()
            asyncio.run(integration(root,receiver))
        finally:
            if receiver.poll() is None:
                receiver.terminate();receiver.wait(timeout=5)

        p=subprocess.Popen([sys.executable,str(root/"dashboard.py"),"--port","18765"],stdout=subprocess.PIPE)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18765/api/events",timeout=1) as res:
                        snapshot=json.load(res)
                    break
                except OSError: time.sleep(.1)
            else: raise AssertionError("Dashboard not ready")
            assert snapshot["active"]==[] and len(snapshot["events"])>0
            request=urllib.request.Request("http://127.0.0.1:18765/api/release",data=b"updated")
            try:
                urllib.request.urlopen(request)
                raise AssertionError("Unexpected mutable dashboard endpoint")
            except urllib.error.HTTPError as e: assert e.code==501
            print("PASS: observer dashboard real HTTP endpoint, historical events and no release control")
        finally:
            p.terminate();p.wait()
