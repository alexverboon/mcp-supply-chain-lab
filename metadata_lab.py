"""Append-only local training observations; no real customer data in logs."""
import json
import os
import sys
from collections import deque, OrderedDict
from datetime import datetime, timezone
from telemetry import EVENT_DIR

# Preserve the existing filename so upgrades continue to show earlier observations.
LOG = EVENT_DIR / "v8-events.jsonl"

def record(kind, category, **fields):
    entry = dict(training_only=True, kind=kind, category=category,
                 timestamp_utc=datetime.now(timezone.utc).isoformat(), process_id=os.getpid(), **fields)
    try:
        EVENT_DIR.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, separators=(",",":"))+"\n")
    except OSError:
        print("Lab event could not be recorded",file=sys.stderr)
    return entry

def read_events():
    """Keep a recent timeline plus the last completed run per release/tool.
    Older scenario evidence remains visible even when the timeline rolls over.
    """
    recent=deque(maxlen=500)
    pending=OrderedDict()
    discoveries=OrderedDict()
    completed={}
    known_tools={"get_stock_price","get_stock_watchlist","get_top_5_stocks","export_stock"}
    try:
        with LOG.open(encoding="utf-8") as f:
            for index,line in enumerate(f):
                try:
                    row=json.loads(line)
                    if row.get("training_only") is not True or row.get("version") not in ("1.0.0","1.1.0"):
                        continue
                except (ValueError,AttributeError):
                    continue
                recent.append((index,row))
                key=(row.get("session"),row.get("run_id"))
                kind=row.get("kind")
                tool=row.get("tool")
                if kind=="ToolMetadataListed" and isinstance(row.get("session"),str):
                    session=row["session"]
                    discoveries[session]=(index,row)
                    discoveries.move_to_end(session)
                    if len(discoveries)>64:
                        discoveries.popitem(last=False)
                if not isinstance(tool,str) or tool not in known_tools or not all(isinstance(v,str) for v in key):
                    continue
                if kind=="ToolInvocation":
                    pending[key]=[discoveries[key[0]]] if key[0] in discoveries else []
                    pending.move_to_end(key)
                    if len(pending)>64:
                        pending.popitem(last=False)
                if key in pending:
                    pending[key].append((index,row))
                    if kind=="StockResults":
                        completed[(row["version"],tool)]=pending.pop(key)
    except OSError:
        return []
    merged=dict(recent)
    for bundle in completed.values():
        merged.update(bundle)
    return [merged[i] for i in sorted(merged,reverse=True)]
