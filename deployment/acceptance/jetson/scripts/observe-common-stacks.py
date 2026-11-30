"""Temporary diagnostic wrapper: sample code locations only, never frame values."""
import json
import os
import runpy
import sys
import threading
import time
import traceback
from pathlib import Path


def sample(stop, main):
    path = Path(__file__).with_name('incident')/'final-acceptance'/'common-main-stacks.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', buffering=1) as stream:
        os.chmod(path, 0o600)
        while not stop.wait(.1):
            frame = sys._current_frames().get(main)
            rows = [{'file':row.filename,'line':row.lineno,'function':row.name}
                    for row in traceback.extract_stack(frame)] if frame else []
            stream.write(json.dumps({'wall_ms':time.time_ns()//1_000_000,'pid':os.getpid(),'stack':rows})+'\n')


def main():
    stop = threading.Event()
    threading.Thread(target=sample,args=(stop,threading.get_ident()),daemon=True).start()
    sys.path.insert(0,str(Path.cwd()))
    sys.argv=['uvicorn',*sys.argv[1:]]
    try:runpy.run_module('uvicorn',run_name='__main__')
    finally:stop.set()


if __name__ == '__main__':main()
