"""Routine guidance uses task state and the project recommendation without inference."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.agent_runtime import quick_answers
from homebrain.agent_runtime.guidance import next_step


@pytest.mark.parametrize('state,fragment',[
    ('recording','Finish recording'),('saved','confirm only the outcome'),
    ('incomplete','Reconcile'),('unknown','must not be repeated'),
    ('saving','Wait for the bound native operation'),('needs_review','exact validation report')])
def test_semantics_ignore_conflicting_action_order(state,fragment):
    session={'state':state,'permitted_actions':['stop','prepare_session'],'project_state':{}}
    assert fragment in next_step(session)
    session['permitted_actions'].reverse()
    assert fragment in next_step(session)


def test_project_recommendation_and_block_reason_own_the_next_step(monkeypatch):
    native=AsyncMock(return_value={'authority':'synthetic readback'})
    monkeypatch.setattr(quick_answers,'status',native)
    session={'project_state':{'operator':{'recommended_action':{
        'label':'Capture settled views','blocked_reason':'Tank front view expired','prerequisites':['Reconnect Tank']}}},
        'instruction':'Studio must be idle during relocation.','permitted_actions':['stop']}
    message,evidence=asyncio.run(quick_answers.next_step(None,session))
    assert 'Capture settled views' in message and 'Tank front view expired' in message
    assert 'Studio must be idle' in message and 'Reconnect Tank' in message
    assert evidence['project_operator']==session['project_state']['operator']


def test_manual_control_guidance_does_not_require_recording():
    message=next_step({'state':'enabled','project_state':{'control_only':True},'permitted_actions':['stop']})
    assert 'without a dataset' in message and 'Record only' in message


def test_which_camera_uses_visible_namespace_without_querying_retained_robot():
    runtime=SimpleNamespace(lab=SimpleNamespace(snapshot=AsyncMock()),store=SimpleNamespace(audit=lambda *args:None))
    view={'robot_id':'tank','camera_role':'front','domain':'simulation'}
    result=asyncio.run(quick_answers.execute(runtime,'Which camera?','retained-so101',view))
    assert 'TANK · front · simulation' in result['message']
    assert result['sources'][0]['result']['policy_input'] is False
    runtime.lab.snapshot.assert_not_awaited()


def test_native_status_retains_the_healthy_source_when_an_unrelated_service_times_out():
    from homebrain.agent_runtime.evidence import status
    async def observed(owner,path):
        if owner=='explorer':raise TimeoutError('fixture service timeout')
        return {'available':True,'data':{'recording':{'state':'idle'},'preview':{}}}
    fixture=SimpleNamespace(native=SimpleNamespace(observed=observed))
    result=asyncio.run(status(fixture,None))
    assert result['availability']['studio']['available']
    assert not result['availability']['explorer']['available']
    assert result['studio']['recording']['state']=='idle'


@pytest.mark.parametrize('mode',[None,'manual'])
def test_prepared_project_requires_start_control_before_recording_without_inventing_leader(monkeypatch,mode):
    monkeypatch.setattr(quick_answers,'status',AsyncMock(return_value={'studio':{'teleoperation':{'active':False}}}))
    session={'robot_id':'so101','state':'prepared','readiness':{'native_control_active':False,'input_mode':mode},
        'instruction':'Legacy text says use the leader.','project_state':{'operator':{
            'recommended_action':{'action':'start_recording','label':'Start recording','prerequisites':['Approved native leader']}}}}
    message,evidence=asyncio.run(quick_answers.next_step(None,session))
    assert 'Next: press Start control for SO101' in message and 'leader' not in message
    assert ('manual mode' in message)==(mode=='manual')


def test_project_recording_guidance_respects_active_ownership_and_current_native_readback(monkeypatch):
    monkeypatch.setattr(quick_answers,'status',AsyncMock(return_value={}))
    session={'robot_id':'so101','readiness':{'native_control_active':True,'native_control_owned':False},
        'project_state':{'operator':{'recommended_action':{'action':'start_recording','label':'Start recording'}}}}
    assert 'explicit control handoff' in asyncio.run(quick_answers.next_step(None,session))[0]
    session['readiness']['native_control_owned']=True
    assert 'Next: Start recording' in asyncio.run(quick_answers.next_step(None,session))[0]
