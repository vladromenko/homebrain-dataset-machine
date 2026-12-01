import asyncio
from types import SimpleNamespace
from homebrain.store import Store
from homebrain.agent_runtime.runtime import Runtime


def test_next_collection_identifies_actual_task_and_gap_without_model(tmp_path):
    calls=[]
    async def call(method,params):
        calls.append((method,params))
        if method=='task_card':return {'title':'Actual next scene','task_id':params['target']}
        value={'action':'readiness','label':'Check readiness'}
        if params['field']=='explanation':value={'instruction':'Prepare the project scene.','operator':{
            'next_eligible_task':{'task_id':'allocation-7','coverage_gap':'Family F1 missing one independent source group','reason':'Unrecorded development allocation'}}}
        return {'task_id':params['target'],'value':value,'source':{'authority':'fixture project owner'}}
    runtime=Runtime({},Store(str(tmp_path/'memory.sqlite')),SimpleNamespace(swarm=SimpleNamespace(call=call)),'fixture')
    async def collect():return [row async for row in runtime.answer('What should I record next?','operator',None)]
    rows=asyncio.run(collect());assert 'allocation-7' in rows[0]['text'] and 'Family F1' in rows[0]['text']
    assert calls[-1]==('task_card',{'target':'allocation-7'}) and runtime.background is None


def test_motor_collection_guidance_uses_native_start_prerequisite():
    from homebrain.agent_runtime.project_facts import inspect,message
    async def call(method,params):
        if method=='task_card':return {'title':'Motor G02'}
        value={'label':'Start recording'}
        if params['field']=='explanation':value={'instruction':'Record a demonstration','operator':{
            'recommended_action':{'action':'start_recording'},'next_eligible_task':{'task_id':'motor-train-g02-t01'}}}
        return {'value':value}
    session={'project_id':'smart-swarm','task_id':'motor-train-g02-t01','robot_id':'so101',
             'project_state':{'operator':{'task_kind':'motor_demonstration'}},'readiness':{'native_control_active':False,'input_mode':'leader'}}
    evidence=asyncio.run(inspect(SimpleNamespace(swarm=SimpleNamespace(call=call)),session))
    assert 'Start control' in message('collection',evidence)
    assert evidence['collection_scope']=='motor_development'


def test_motor_progress_uses_selected_scope_without_conflating_story_counts():
    from homebrain.agent_runtime.project_facts import message
    evidence={'collection_scope':'motor_development','value':{'saved_raw':99,'source_groups':{'scopes':{
        'motor_development':{'saved_raw':3,'admitted_motor_demonstrations':3},'study':{'saved_raw':96}}}}}
    result=message('progress',evidence)
    assert 'admitted_motor_demonstrations' in result and '96' not in result and '99' not in result
