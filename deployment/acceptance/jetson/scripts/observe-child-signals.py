"""Preserve signal provenance for the authorized local test child only."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

path=Path(sys.argv[1]);command=sys.argv[2:];assert command
signals={signal.SIGTERM,signal.SIGINT};previous=signal.pthread_sigmask(signal.SIG_BLOCK,signals)


def child_mask():signal.pthread_sigmask(signal.SIG_SETMASK,previous)


def record(value):
    with path.open('a') as handle:handle.write(json.dumps({'wall_time':time.time(),**value})+'\n')


child=subprocess.Popen(command,preexec_fn=child_mask)
record({'event':'started','parent_pid':os.getpid(),'child_pid':child.pid,'command':command})
while child.poll() is None:
    info=signal.sigtimedwait(signals,.2)
    if info is not None:
        try:name=Path('/proc',str(info.si_pid),'comm').read_text().strip()
        except OSError:name='unavailable'
        record({'event':'signal_to_wrapper','signal':info.si_signo,'sender_pid':info.si_pid,'sender_uid':info.si_uid,'sender_process_name':name,'code':info.si_code})
        try:os.kill(child.pid,info.si_signo)
        except ProcessLookupError:pass
code=child.wait();record({'event':'finished','child_returncode':code,'sender_known_only_if_signal_to_wrapper_was_recorded':True})
raise SystemExit(code if code>=0 else 128-code)
