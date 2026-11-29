"""Asynchronous station confirmation cannot clear a newer camera revision."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.contracts import ActionRequest
from homebrain.lab.service import Lab
from homebrain.lab.project_effects import bind,terminal
from homebrain.lab.recovery import project_operations


def request(action,key):
    return ActionRequest(action=action,project_id='smart-swarm',session_id='station-setup',
        expected_revision=1,idempotency_key=key,arguments={'framing_receipt_sha256':'a'*64})


@pytest.mark.parametrize('new_change',[False,True])
def test_pending_confirmation_effect_uses_bound_capture_and_exact_geometry(tmp_path,new_change):
    lab=Lab({'runtime':str(tmp_path)})
    geometry={'revision':3,'change_id':'first','requires_recheck':True}
    lab.journal.profile('camera_geometry',geometry)
    capture=request('capture_station','capture-fixture');row,_=lab.journal.intent(capture);bind(lab,row['id'],capture)
    result=lab.result(row['id'],'accepted',1,acknowledgement={'sha256':'a'*64,'views':{'source':'synthetic_test'}})
    terminal(lab,row['id'],capture,result);lab.journal.complete(row['id'],result)
    confirm=request('confirm_station','confirm-fixture');row,_=lab.journal.intent(confirm);bind(lab,row['id'],confirm)
    lab.journal.complete(row['id'],lab.result(row['id'],'pending',1,acknowledgement={'project_operation_id':'peer-fixture'}))
    if new_change:lab.journal.profile('camera_geometry',{**geometry,'change_id':'newer'})
    accepted=lab.result('peer-fixture','accepted',1,acknowledgement={})
    lab.swarm=SimpleNamespace(call=AsyncMock(return_value=accepted))
    asyncio.run(project_operations(lab,{'session_id':'station-setup'}))
    assert lab.journal.profile('camera_geometry')['requires_recheck'] is new_change
    lab.journal.profile('camera_geometry',{**geometry,'change_id':'later','requires_recheck':True})
    terminal(lab,row['id'],confirm,accepted)
    assert lab.journal.profile('camera_geometry')['requires_recheck'] is True


def test_framing_review_cannot_acknowledge_a_new_view(tmp_path):
    from homebrain.lab.transitions import review_viewpoint
    lab=Lab({'runtime':str(tmp_path)})
    lab.journal.profile('camera_geometry',{'revision':3,'change_id':'new','requires_recheck':True})
    lab.vision=SimpleNamespace(status=lambda:{'state':'Ready','scene':{'quality':{'dark':False}}})
    with pytest.raises(ValueError,match='overview changed'):
        asyncio.run(review_viewpoint(lab,{'receipts':[]},{'framing_checked':True,'geometry':{'revision':3,'change_id':'old'}}))
    assert lab.journal.profile('camera_geometry')['requires_recheck']


@pytest.mark.parametrize('kind,local',[('component_pilot',True),('technical_hardware_check',True),('distributed_story',False),('station',False)])
def test_so101_diagnostic_framing_scope_does_not_change_story_gates(kind,local):
    from homebrain.lab.project_effects import component
    session={'task_id':'fixture','project_state':{'operator':{'task_kind':kind}}}
    assert component(session) is local


def test_technical_framing_review_records_actual_agent_without_station_qualification(tmp_path):
    from homebrain.lab.transitions import review_viewpoint
    lab=Lab({'runtime':str(tmp_path)})
    geometry={'revision':3,'change_id':'current','requires_recheck':True}
    lab.journal.profile('camera_geometry',geometry)
    lab.vision=SimpleNamespace(status=lambda:{'state':'Ready','scene':{'quality':{'dark':False}}})
    session={'task_id':'so101-technical-hardware-check','receipts':[]}
    receipt=asyncio.run(review_viewpoint(lab,session,{'framing_checked':True,'geometry':{'revision':3,'change_id':'current'}}))
    assert receipt['source']=='agent_framing_review' and receipt['actor']=='codex_agent'
    assert not receipt['metric_geometry_valid'] and not receipt['scientific_station_qualification']
    assert lab.journal.profile('camera_geometry')['requires_recheck'] is True


def test_agent_technical_start_cannot_enable_leader_or_issue_a_permit():
    from unittest.mock import Mock
    from homebrain.lab.project_native import enable
    lab=SimpleNamespace(controls=SimpleNamespace(permit=Mock()),studio=SimpleNamespace(enable=AsyncMock()))
    session={'project_state':{'operator':{'task_kind':'technical_hardware_check'}}}
    native={'teleoperation':{'active':False},'recording':{'active':False},'hardware_stop_generation':7}
    with pytest.raises(PermissionError,match='manual input only'):
        asyncio.run(enable(lab,session,{},native,{'input_mode':'leader','expected_native_generation':7}))
    lab.controls.permit.assert_not_called()
    lab.studio.enable.assert_not_called()
