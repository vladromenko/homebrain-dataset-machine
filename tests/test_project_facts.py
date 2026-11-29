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
