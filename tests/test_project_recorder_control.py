"""The native writer retains manual authority when teleoperation hands over the arm."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.contracts import SessionSnapshot
from homebrain.lab.project_control_scope import readback
from homebrain.lab.service import Lab


@pytest.mark.parametrize('teleoperation,recording',[(True,False),(False,True),(False,False)])
def test_actual_active_native_owner_can_be_controller_or_writer(teleoperation,recording):
    session={'session_id':'pilot','readiness':{}}
    lab=SimpleNamespace(native=SimpleNamespace(request=AsyncMock(return_value={'active':{'operation_id':'owned'}})),
        controls=SimpleNamespace(leases=SimpleNamespace(entries={'owned':{'session_id':'pilot'}})))
    asyncio.run(readback(lab,session,{'teleoperation':{'active':teleoperation},'recording':{'active':recording}}))
    assert session['readiness']['native_control_active'] is (teleoperation or recording)
    assert session['readiness']['native_control_owned'] is (teleoperation or recording)
    if teleoperation or recording:lab.native.request.assert_awaited_once()
    else:lab.native.request.assert_not_awaited()


def test_project_snapshot_preserves_its_owned_recorders_control_readback(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    value=SessionSnapshot(session_id='pilot',project_id='smart-swarm',task_id='component-pilot-1',robot_id='so101',
        domain='physical',instruction='Technical writer handover fixture.',state='record',native_ids={'studio_dataset_id':'ds_'+'a'*16}).model_dump()
    lab.journal.save_session(value)
    lab.swarm.call=AsyncMock(return_value=deepcopy(value))
    lab.controls=SimpleNamespace(leases=SimpleNamespace(entries={'writer':{'session_id':'pilot'}}),
        connections={'pilot':{'input_epoch':'browser-epoch','input_mode':'manual'}})
    status={'hardware_stop_generation':7,'teleoperation':{'active':False},
        'recording':{'active':True,'state':'recording','dataset_id':'ds_'+'a'*16}}
    lab.native.request=AsyncMock(side_effect=[status,{'active':{'operation_id':'writer'}},status])
    current=asyncio.run(lab.snapshot('pilot'))
    assert current['readiness']['native_control_active'] is True
    assert current['readiness']['native_control_owned'] is True
    assert current['recording']['active'] is True


def test_foreign_writer_never_grants_project_manual_ownership():
    session={'session_id':'pilot','readiness':{}}
    lab=SimpleNamespace(native=SimpleNamespace(request=AsyncMock(return_value={'active':{'operation_id':'foreign'}})),
        controls=SimpleNamespace(leases=SimpleNamespace(entries={})))
    asyncio.run(readback(lab,session,{'teleoperation':{'active':False},'recording':{'active':True}}))
    assert session['readiness']['native_control_active'] is True
    assert session['readiness']['native_control_owned'] is False
