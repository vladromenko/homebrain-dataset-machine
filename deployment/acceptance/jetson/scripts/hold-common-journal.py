"""Bounded rollback-only contention probe; never changes journal rows or native state."""
import json
import sqlite3
import sys
import time
from pathlib import Path

path=Path(sys.argv[1]).resolve();duration=float(sys.argv[2])
assert path.name=='lab.sqlite' and path.is_file() and 0<duration<=2
db=sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=3)
try:
    db.execute('BEGIN IMMEDIATE')
    print(json.dumps({'kind':'locked','wall_ms':time.time_ns()//1_000_000}),flush=True)
    time.sleep(duration)
finally:
    db.rollback();db.close()
    print(json.dumps({'kind':'released','wall_ms':time.time_ns()//1_000_000}),flush=True)
