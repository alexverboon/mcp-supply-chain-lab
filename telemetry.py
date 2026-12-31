"""Dedicated local training-event directory (not endpoint sensor telemetry)."""
from pathlib import Path
EVENT_DIR = Path(__file__).resolve().parent / "training-events"
