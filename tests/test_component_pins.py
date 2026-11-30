"""The native sensor lock and declared installed adapter must name one revision."""
import json
from pathlib import Path


def test_sim_observer_source_lock_matches_declared_explorer_adapter():
    root=Path(__file__).resolve().parents[1]
    components=json.loads((root/'deployment/components.json').read_text())
    observer=json.loads((root/'deployment/rviz/sim-observer-lock.json').read_text())
    assert observer['native_revision']==components['components']['explorer']['adapter_commit']
