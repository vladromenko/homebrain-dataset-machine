"""One project read does not cache native STOP, focus, owner or peer revision admission."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.lab.service import Lab
from homebrain.lab.contracts import ActionRequest,SessionSnapshot
from homebrain.native_adapters.control import Controls


@pytest.fixture
def prepared(tmp_path,monkeypatch):
    lab=Lab({'runtime':str(tmp_path)})
    session=SessionSnapshot(session_id='component-pilot-1',task_id='component-pilot-1',
        project_id='smart-swarm',robot_id='so101',domain='physical',revision=1,instruction='Inert native boundary.',
        native_ids={'studio_dataset_id':'ds_prepared'},project_state={'input_mode':'leader','input_mode_bound':True,
        'operator':{'task_kind':'component_pilot','phase_authority':{'control_target':'so101'}}}).model_dump()
    lab.journal.save_session(session)
    events=[]
    async def snapshot(_identifier):events.append('snapshot');return deepcopy(session)
    lab.snapshot=AsyncMock(side_effect=snapshot)
    entry={'input_epoch':'focused','input_mode':'leader'}
    native={'hardware_stop_generation':9,'recording':{'active':False},'teleoperation':{'active':True}}
    lease={'active':{'operation_id':'controller-operation'}}
    async def request_native(_service,path,body=None):
        assert body is None,'Common Start admission must not send a native command'
        events.append(path);return deepcopy(native if path=='/api/lab/status' else lease)
    lab.native.request=AsyncMock(side_effect=request_native)
    lab.controls=SimpleNamespace(lab=lab,require=lambda scope:entry,permit=Mock(return_value='recording-permit'),
        leases=SimpleNamespace(entries={'controller-operation':{'session_id':session['session_id']}}))
    lab.controls.record_permit=Controls.record_permit.__get__(lab.controls)
    async def yield_inference(_lab):events.append('yield')
    monkeypatch.setattr('homebrain.lab.workload.yield_inference',AsyncMock(side_effect=yield_inference))
    lab.swarm.call=AsyncMock(return_value=lab.result('peer-operation','accepted',2))
    request=ActionRequest(action='start_recording',project_id='smart-swarm',session_id=session['session_id'],
        target_id=session['task_id'],expected_revision=1,idempotency_key='single-project-snapshot',
        arguments={'explicit_user_start':True,'input_mode':'leader','expected_native_generation':9,'expected_input_epoch':'focused'})
    return lab,session,native,lease,entry,events,request


def test_one_snapshot_keeps_fresh_native_owner_and_forwards_bound_mode_and_revision(prepared):
    lab,session,native,lease,entry,events,request=prepared
    result=asyncio.run(lab.action(request))
    assert result['status']=='accepted'
    lab.snapshot.assert_awaited_once_with(session['session_id'])
    assert events==['snapshot','yield','/api/lab/status','/api/lab/lease']
    lab.controls.permit.assert_called_once_with(session,9,'ds_prepared')
    method,outgoing=lab.swarm.call.await_args.args
    assert method=='action' and outgoing['expected_revision']==1
    assert outgoing['arguments']=={'explicit_user_start':True,'input_mode':'leader'}


@pytest.mark.parametrize('change',['stop','focus','foreign_owner','mode','controller_stopped'])
def test_changes_while_yielding_are_checked_from_native_and_input_owner_before_peer(prepared,monkeypatch,change):
    lab,session,native,lease,entry,events,request=prepared
    async def yielding(_lab):
        if change=='stop':native['hardware_stop_generation']=10
        if change=='focus':entry['input_epoch']='blurred'
        if change=='foreign_owner':lease['active']['operation_id']='foreign-operation'
        if change=='mode':request.arguments['input_mode']='manual'
        if change=='controller_stopped':native['teleoperation']['active']=False
    monkeypatch.setattr('homebrain.lab.workload.yield_inference',AsyncMock(side_effect=yielding))
    result=asyncio.run(lab.action(request))
    assert result['status']=='rejected'
    lab.snapshot.assert_awaited_once()
    lab.controls.permit.assert_not_called();lab.swarm.call.assert_not_awaited()


def test_initial_changed_project_revision_rejects_before_native_or_permit(prepared):
    lab,session,native,lease,entry,events,request=prepared
    session['revision']=2
    result=asyncio.run(lab.action(request))
    assert result['status']=='rejected' and 'revision changed' in result['message']
    lab.native.request.assert_not_awaited();lab.controls.permit.assert_not_called()
    lab.swarm.call.assert_not_awaited()


def test_revision_changed_after_snapshot_remains_fenced_by_peer_without_native_start(prepared,monkeypatch):
    lab,session,native,lease,entry,events,request=prepared
    peer_revision=[1]
    async def yielding(_lab):peer_revision[0]=2
    async def peer(method,outgoing):
        assert method=='action' and outgoing['expected_revision']==1
        if outgoing['expected_revision']!=peer_revision[0]:raise ValueError('STALE_REVISION. Refresh the project snapshot')
        raise AssertionError('The changed project revision must not admit native Start')
    lab.swarm.call=AsyncMock(side_effect=peer)
    monkeypatch.setattr('homebrain.lab.workload.yield_inference',AsyncMock(side_effect=yielding))
    result=asyncio.run(lab.action(request))
    assert result['status']=='rejected' and 'STALE_REVISION' in result['message']
    lab.snapshot.assert_awaited_once()
    assert all(call.args[2:] in ((),(None,)) for call in lab.native.request.await_args_list)


def test_enable_keeps_second_fresh_project_phase_check_before_native_enable(prepared):
    lab,session,native,lease,entry,events,request=prepared
    request=request.model_copy(update={'action':'enable_control'})
    changed=deepcopy(session);changed['revision']=2
    lab.snapshot=AsyncMock(side_effect=[session,changed])
    result=asyncio.run(lab.action(request))
    assert result['status']=='rejected' and 'revision changed' in result['message']
    assert lab.snapshot.await_count==2
    lab.native.request.assert_not_awaited();lab.controls.permit.assert_not_called()


def test_direct_control_and_peer_calls_retain_optional_snapshot_fallback(prepared):
    from homebrain.lab.project_dispatch import peer_action
    lab,session,native,lease,entry,events,request=prepared
    asyncio.run(lab.project_control(request))
    assert lab.snapshot.await_count==1
    asyncio.run(peer_action(lab,'direct-peer-operation',request))
    assert lab.snapshot.await_count==2
