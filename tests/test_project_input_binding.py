"""Task mode provenance remains authoritative across common controller metadata."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.lab.contracts import SessionSnapshot
from homebrain.lab.project_native import enable
from homebrain.lab.service import Lab
from homebrain.native_adapters.so101_input import mode


def test_prepared_pilot_rejects_conflicting_control_before_native_enable():
    session={'session_id':'pilot','project_state':{'input_mode':'leader','input_mode_bound':True,
        'operator':{'task_kind':'component_pilot'}}}
    lab=SimpleNamespace(controls=SimpleNamespace(permit=Mock()),studio=SimpleNamespace(enable=AsyncMock()))
    native={'teleoperation':{'active':False},'recording':{'active':False},'hardware_stop_generation':7}
    with pytest.raises(PermissionError,match='bound to leader'):
        asyncio.run(enable(lab,session,{},native,{'input_mode':'manual','expected_native_generation':7}))
    lab.controls.permit.assert_not_called();lab.studio.enable.assert_not_awaited()
    assert session['project_state']['input_mode']=='leader'


def test_unprepared_pilot_requires_explicit_prepare_before_control():
    session={'session_id':'pilot','project_state':{'input_mode':'leader','input_mode_bound':False,
        'operator':{'task_kind':'component_pilot'}}}
    lab=SimpleNamespace(controls=SimpleNamespace(permit=Mock()),studio=SimpleNamespace(enable=AsyncMock()))
    native={'teleoperation':{'active':False},'recording':{'active':False},'hardware_stop_generation':7}
    with pytest.raises(PermissionError,match='Prepare this pilot'):
        asyncio.run(enable(lab,session,{},native,{'input_mode':'leader','expected_native_generation':7}))
    lab.controls.permit.assert_not_called();lab.studio.enable.assert_not_awaited()


@pytest.mark.parametrize('bound,source',[(True,'prepared_attempt'),(False,'native_recording_provenance'),(False,'replacement_lineage'),(False,'original_leader_default')])
def test_bound_snapshot_cannot_inherit_stale_common_manual_profile(tmp_path,bound,source):
    lab=Lab({'runtime':str(tmp_path)})
    value=SessionSnapshot(session_id='pilot',project_id='smart-swarm',task_id='component-pilot-1',robot_id='so101',
        domain='physical',instruction='Inert mode binding regression.',project_state={'input_mode':'leader','input_mode_bound':bound,'operator':{'input_mode':{'source':source}}}).model_dump()
    lab.journal.save_session(value);lab.journal.profile('input-mode:pilot',{'input_mode':'manual'})
    lab.swarm.call=AsyncMock(return_value=deepcopy(value))
    native={'hardware_stop_generation':7,'teleoperation':{'active':False},'recording':{'active':False}}
    lab.native.request=AsyncMock(return_value=native)
    current=asyncio.run(lab.snapshot('pilot'))
    assert current['project_state']['input_mode']=='leader' and current['project_state']['input_mode_bound'] is bound


def test_original_ordinary_mode_selection_remains_explicit_and_independent():
    session={'project_state':{}}
    assert mode({'input_mode':'leader'},session)=='leader'
    assert mode({'input_mode':'manual'},session)=='manual'


@pytest.mark.parametrize('source',['prepared_attempt','native_recording_provenance','replacement_lineage'])
def test_native_and_replacement_mode_provenance_cannot_be_overwritten(source):
    session={'project_state':{'input_mode':'leader','input_mode_bound':False,'operator':{'input_mode':{'source':source}}}}
    with pytest.raises(PermissionError):mode({'input_mode':'manual'},session)
    assert session['project_state']['input_mode']=='leader'
