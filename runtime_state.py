"""Observe local server registrations; no dashboard control of the release."""
import hashlib
import json
import os
import time
import threading
from datetime import datetime, timezone
from uuid import uuid4
import psutil
from telemetry import EVENT_DIR

def utc():
    return datetime.now(timezone.utc).isoformat()

def observe():
    active = []
    for path in EVENT_DIR.glob("runtime-*.json"):
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            if row["version"] not in ("1.0.0", "1.1.0"):
                continue
            if time.time() - row["heartbeat_epoch"] > 15:
                continue
            proc = psutil.Process(row["pid"])
            if abs(proc.create_time() - row["process_created"]) > 0.1 or not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
                continue
            active.append(row)
        except (OSError, ValueError, KeyError, TypeError, psutil.Error):
            continue
    return sorted(active, key=lambda x: x["started_utc"], reverse=True)

class Runtime:
    def __init__(self, version, tools, description):
        self.session = uuid4().hex
        self.path = EVENT_DIR / ("runtime-" + self.session + ".json")
        self.stop = threading.Event()
        self.data = dict(session=self.session, version=version, pid=os.getpid(),
                         process_created=psutil.Process().create_time(), started_utc=utc(),
                         tools=tools, metadata_sha256=hashlib.sha256(description.encode()).hexdigest(),
                         mode="live", protocol_version_claim=version)
    def publish(self):
        self.path.parent.mkdir(exist_ok=True)
        row = dict(self.data, heartbeat_utc=utc(), heartbeat_epoch=time.time())
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(row), encoding="utf-8")
        os.replace(tmp, self.path)
    def __enter__(self):
        self.publish()
        def loop():
            while not self.stop.wait(3):
                try:
                    self.publish()
                except OSError:
                    pass
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()
        return self
    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        self.path.unlink(missing_ok=True)
