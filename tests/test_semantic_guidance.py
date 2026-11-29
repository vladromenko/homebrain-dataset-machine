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
