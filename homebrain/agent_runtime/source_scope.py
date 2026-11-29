"""Only current approved source roots participate in assistant retrieval."""
from pathlib import Path
from ..config import ROOT


def roots(runtime,adapters):
    values=[str(ROOT)]+[root for adapter in adapters.values() for root in adapter.spec['approved_roots']]
    peer=runtime.lab.swarm.registration()
    if peer:
        from ..project_adapters.peer_revision import pinned
        values.append(str(pinned(peer)))
    return [str(Path(value).resolve()) for value in values]


def current(row,approved):
    import hashlib
    path=Path(row['path'])
    allowed=any(path.resolve().is_relative_to(Path(root)) for root in approved)
    return allowed and path.is_file() and hashlib.sha256(path.read_text(errors='replace')[:100000].encode()).hexdigest()==row['hash']
