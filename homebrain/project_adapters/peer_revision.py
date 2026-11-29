"""Consume a published peer revision without importing another chat's unfinished edits."""
import re
import fcntl
import subprocess
from pathlib import Path
from ..lab.handover import directory


def pinned(descriptor):
    source=Path(descriptor['repository_path']).resolve()
    revision=descriptor.get('source_commit',descriptor.get('commit',''))
    if not re.fullmatch(r'[a-f0-9]{40}',revision):
        raise ValueError('Project handover requires an exact published source revision')
    observed=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    dirty=subprocess.check_output(['git','-C',str(source),'status','--porcelain'],text=True).strip()
    if observed==revision and not dirty:
        return source
    cache=directory().parent/'project-sources'/revision
    cache.parent.mkdir(parents=True,exist_ok=True)
    with (cache.parent/'.pin.lock').open('a') as reservation:
        fcntl.flock(reservation,fcntl.LOCK_EX)
        if not cache.exists():
            subprocess.run(['git','-C',str(source),'worktree','add','--detach','--quiet',str(cache),revision],check=True)
    actual=subprocess.check_output(['git','-C',str(cache),'rev-parse','HEAD'],text=True).strip()
    changed=subprocess.check_output(['git','-C',str(cache),'status','--porcelain'],text=True).strip()
    if actual!=revision or changed:
        raise ValueError('Pinned project source changed; retain its owner and repair the published checkout')
    return cache
