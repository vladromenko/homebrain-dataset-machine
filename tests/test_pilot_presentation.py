"""Prepared component-pilot evidence has markers but is not a full story."""
import importlib.util
import sys
from types import ModuleType,SimpleNamespace
from unittest.mock import Mock
from homebrain.config import ROOT


def test_component_pilot_markers_do_not_require_a_story_card(monkeypatch,tmp_path):
    story=Mock(side_effect=AssertionError('A pilot has no full story card'))
    modules={'smart_swarm':{},'smart_swarm.cli':{'settings':lambda:None},
        'smart_swarm.lab_api':{'HomebrainProject':object},
        'smart_swarm.lab_domain':{'session_state':lambda *args:{'markers':{},'task_kind':'component_pilot'},'relocation_readiness':Mock()},
        'smart_swarm.physical_story_operator':{'archived_rgb_started':Mock()},
        'smart_swarm.physical_story_source':{'story_phases':story}}
    for name,values in modules.items():
        module=ModuleType(name);module.__dict__.update(values);monkeypatch.setitem(sys.modules,name,module)
    specification=importlib.util.spec_from_file_location('fixture_swarm_host',ROOT/'homebrain/project_adapters/swarm_host.py')
    host=importlib.util.module_from_spec(specification);specification.loader.exec_module(host)
    facade=SimpleNamespace(domain=SimpleNamespace(config={'data_root':tmp_path}))
    for phase in ('prepared','recording','saved','needs_review'):
        snapshot={'task_id':'component-pilot-1','state':phase,'project_state':{}}
        assert host.enrich(facade,snapshot) is snapshot
    story.assert_not_called()
