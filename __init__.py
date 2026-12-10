"""Local-only, bounded aggregate telemetry from the native tool observer."""
from __future__ import annotations
import logging
import os
import re
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path

LOG = logging.getLogger("plugins.tool-observability")
RETENTION_DAYS = 30
MAX_TOOLS_PER_DAY = 256
_WRITE_LOCK = threading.Lock()
_NAME = re.compile(r"^[A-Za-z0-9_:-]{1,128}$")
_SCHEMA = """CREATE TABLE IF NOT EXISTS daily (
 day TEXT NOT NULL, tool TEXT NOT NULL, status TEXT NOT NULL,
 calls INTEGER NOT NULL, timed_calls INTEGER NOT NULL,
 duration_sum_ms INTEGER NOT NULL, duration_max_ms INTEGER NOT NULL,
 output_bytes INTEGER NOT NULL, measured_outputs INTEGER NOT NULL,
 slow_calls INTEGER NOT NULL,
 PRIMARY KEY(day,tool,status))"""

def _record(directory: Path, tool_name, status, duration_ms, result, *, now=None):
    day = (now or datetime.now(timezone.utc)).date()
    tool = tool_name if isinstance(tool_name, str) and _NAME.fullmatch(tool_name) else "other"
    outcome = status if status in ("ok", "error", "blocked", "timeout", "cancelled") else "other"
    timed = isinstance(duration_ms, (int, float)) and not isinstance(duration_ms, bool) and 0 <= duration_ms <= 86_400_000
    duration = int(duration_ms) if timed else 0
    measured = isinstance(result, str)
    size = len(result.encode("utf-8", errors="replace")) if measured else 0
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink():
        raise OSError("unexpected plugin data symlink")
    path = directory / "daily.sqlite3"
    if path.is_symlink():
        raise OSError("unexpected metrics symlink")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
    except FileExistsError:
        pass
    with _WRITE_LOCK, closing(sqlite3.connect(path, timeout=0.5)) as db, db:
        db.execute(_SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM daily WHERE day < ?", ((day-timedelta(days=RETENTION_DAYS-1)).isoformat(),))
        row = db.execute("SELECT 1 FROM daily WHERE day=? AND tool=? LIMIT 1",(day.isoformat(),tool)).fetchone()
        if row is None:
            count = db.execute("SELECT COUNT(DISTINCT tool) FROM daily WHERE day=?",(day.isoformat(),)).fetchone()[0]
            if count >= MAX_TOOLS_PER_DAY-1:
                tool = "other"
        db.execute("""INSERT INTO daily VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(day,tool,status) DO UPDATE SET
          calls=calls+1, timed_calls=timed_calls+excluded.timed_calls,
          duration_sum_ms=duration_sum_ms+excluded.duration_sum_ms,
          duration_max_ms=MAX(duration_max_ms,excluded.duration_max_ms),
          output_bytes=output_bytes+excluded.output_bytes,
          measured_outputs=measured_outputs+excluded.measured_outputs,
          slow_calls=slow_calls+excluded.slow_calls""",
          (day.isoformat(),tool,outcome,1,int(timed),duration,duration,size,int(measured),int(timed and duration>=10000)))

def register(ctx):
    def observe(tool_name="", status="", duration_ms=None, result=None, **_ignored):
        try:
            _record(ctx.state.data_dir, tool_name, status, duration_ms, result)
        except (OSError, sqlite3.Error, ValueError, TypeError, OverflowError):
            # No args, results, paths, identifiers or exception text in logs.
            LOG.debug("Local aggregate metric not recorded")
        return None
    ctx.register_hook("post_tool_call", observe)
