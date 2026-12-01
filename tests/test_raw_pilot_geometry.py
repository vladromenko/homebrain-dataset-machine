"""Offline boundary fixtures: raw leader capture never establishes scientific admission."""
import asyncio
from copy import deepcopy
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.contracts import ActionRequest, SessionSnapshot
from homebrain.lab.service import Lab


@pytest.fixture
def raw_pilot(tmp_path,monkeypatch):
    lab=Lab({'runtime':str(tmp_path)})
    session=SessionSnapshot(session_id='component-pilot-1',task_id='component-pilot-1',
        project_id='smart-swarm',robot_id='so101',domain='physical',revision=1,
        instruction='Synthetic raw native capture.',permitted_actions=['start_recording'],
        project_state={'input_mode':'leader','input_mode_bound':True,
                       'operator':{'task_kind':'component_pilot','phase_authority':{'control_target':'so101'}}},
        readiness={'attended_qualification':{'current':False},'motor_training_eligible':False}).model_dump()
    lab.journal.save_session(session)
    geometry={'revision':8,'change_id':'unreviewed-frame','requires_recheck':True}
    lab.journal.profile('camera_geometry',geometry)
    lab.snapshot=AsyncMock(return_value=session)
    lab.project_control=AsyncMock()
    lab.swarm.call=AsyncMock(return_value=lab.result('peer-operation','accepted',2))
    monkeypatch.setattr('homebrain.lab.workload.yield_inference',AsyncMock())
    request=ActionRequest(action='start_recording',project_id='smart-swarm',session_id=session['session_id'],
        target_id=session['task_id'],expected_revision=1,idempotency_key='raw-geometry-fixture',
        arguments={'explicit_user_start':True,'input_mode':'leader','expected_native_generation':9})
    return lab,session,geometry,request


def test_unreviewed_prepared_leader_reaches_existing_native_boundary_and_keeps_pending_receipt(raw_pilot):
    lab,session,geometry,request=raw_pilot
    original=deepcopy(session)
    result=asyncio.run(lab.action(request))
    assert result['status']=='accepted'
    lab.project_control.assert_awaited_once_with(request,session)
    method,outgoing=lab.swarm.call.await_args.args
    assert method=='action' and outgoing['arguments']=={'explicit_user_start':True,'input_mode':'leader'}
    receipt,=result['receipts']
    assert receipt['geometry']=={'revision':8,'change_id':'unreviewed-frame'}
    assert receipt['geometry_review']=='pending' and receipt['motor_training_eligible'] is False
    assert receipt['scientific_station_qualification'] is False and receipt['metric_geometry_valid'] is False
    assert 'actor' not in receipt and 'operator_confirmation' not in receipt
    assert lab.journal.profile('camera_geometry')==geometry and session==original
    assert lab.journal.operations(session['session_id'])[0]['receipts']==[receipt]


def test_productive_motor_capture_uses_same_native_owner_without_scientific_promotion(raw_pilot):
    lab,session,geometry,request=raw_pilot
    session['task_id']='motor-train-g02-t01'
    session['project_state']['operator']['task_kind']='motor_demonstration'
    lab.journal.save_session(session)
    request=request.model_copy(update={'target_id':session['task_id']})
    result=asyncio.run(lab.action(request))
    assert result['status']=='accepted'
    lab.project_control.assert_awaited_once_with(request,session)
    assert result['receipts'][0]['motor_training_eligible'] is False
    assert result['receipts'][0]['scientific_station_qualification'] is False
    assert lab.journal.profile('camera_geometry')==geometry


@pytest.mark.parametrize('change',[{'input_mode':'manual'},{'input_mode_bound':False},
    {'kind':'technical_hardware_check'},{'kind':'distributed_story'},{'robot_id':'tank'},
    {'task_id':'development-1'},{'project_id':'demonstrations'}])
def test_raw_exception_is_limited_to_prepared_so101_leader_component_snapshot(raw_pilot,change):
    lab,session,geometry,request=raw_pilot
    for key,value in change.items():
        if key=='kind':session['project_state']['operator']['task_kind']=value
        elif key in ('input_mode','input_mode_bound'):session['project_state'][key]=value
        else:session[key]=value
    operation,_=lab.journal.intent(request)
    result=asyncio.run(lab.project_action(operation['id'],request))
    assert result['status']=='rejected' and 'Review current pilot framing' in result['message']
    lab.project_control.assert_not_awaited();lab.swarm.call.assert_not_awaited()
    assert not lab.journal.profile('raw-pilot-intent:'+operation['id'])
    assert lab.journal.profile('camera_geometry')==geometry


@pytest.mark.parametrize('action',['start_mobile','mark','grant_relocation','predict','reveal'])
def test_distributed_actions_keep_geometry_gate_even_with_leader_component_metadata(raw_pilot,action):
    lab,session,geometry,request=raw_pilot
    request=request.model_copy(update={'action':action})
    operation,_=lab.journal.intent(request)
    result=asyncio.run(lab.project_action(operation['id'],request))
    assert result['status']=='rejected' and result['receipts']==[]
    lab.project_control.assert_not_awaited();lab.swarm.call.assert_not_awaited()
    assert lab.journal.profile('camera_geometry')==geometry


def test_raw_collection_does_not_bypass_native_owner_stop_or_input_guards(raw_pilot):
    lab,session,geometry,request=raw_pilot
    lab.project_control.side_effect=PermissionError('Native STOP generation changed')
    result=asyncio.run(lab.action(request))
    assert result['status']=='rejected' and result['message']=='Native STOP generation changed'
    assert result['receipts']==[]
    lab.swarm.call.assert_not_awaited()
    assert lab.journal.profile('camera_geometry')==geometry


def test_pending_start_reconciles_original_geometry_context_without_replaying_native_start(raw_pilot):
    from homebrain.lab.recovery import project_operations
    from homebrain.lab.project_effects import terminal
    lab,session,geometry,request=raw_pilot
    lab.swarm.call.return_value=lab.result('peer-operation','pending',1)
    result=asyncio.run(lab.action(request))
    assert result['status']=='pending' and result['receipts']==[]
    lab.journal.profile('camera_geometry',{**geometry,'change_id':'later-view'})
    lab.swarm.call.reset_mock()
    lab.swarm.call.return_value=lab.result('peer-operation','accepted',2)
    asyncio.run(project_operations(lab,session))
    lab.swarm.call.assert_awaited_once_with('operation',{'identifier':'peer-operation'})
    lab.project_control.assert_awaited_once()
    saved=lab.journal.operations(session['session_id'])[0]
    assert saved['receipts'][0]['geometry']['change_id']=='unreviewed-frame'
    terminal(lab,saved['operation_id'],request,saved)
    assert len(saved['receipts'])==1
    assert lab.journal.profile('camera_geometry')['change_id']=='later-view'


@pytest.mark.parametrize('status',['rejected','unknown'])
def test_peer_failure_does_not_claim_recording_accepted(raw_pilot,status):
    lab,session,geometry,request=raw_pilot
    lab.swarm.call.return_value=lab.result('peer-operation',status,1)
    result=asyncio.run(lab.action(request))
    assert result['status']==status and result['receipts']==[]
    assert lab.journal.profile('camera_geometry')==geometry
