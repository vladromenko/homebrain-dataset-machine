"""Mobile scientific capture remains a recording workload while Studio is idle."""
import asyncio
from types import SimpleNamespace
from homebrain.lab.workload import inspect


def test_active_fleet_writer_blocks_unqualified_inference_with_all_controllers_idle(monkeypatch):
    calls = []
    async def request(owner,path):
        calls.append(path)
        if owner=='studio':return {'recording':{'active':False},'teleoperation':{'active':False},'jobs':[]}
        if path=='/api/health':return {'armed':False,'session':{'thread_active':False}}
        if path=='/api/fleet/captures':return {'active':{'capture_id':'synthetic-mobile-capture'}}
        return {'armed':False,'recording':{'thread_active':False}}
    monkeypatch.setattr('homebrain.lab.workload.psutil.virtual_memory',lambda:SimpleNamespace(available=12*2**30))
    lab = SimpleNamespace(native=SimpleNamespace(request=request),config={'min_available_gb':8},
                          journal=SimpleNamespace(unresolved=lambda:[],profile=lambda *args:None))
    result = asyncio.run(inspect(lab))
    assert result['profile']=='Recording' and not result['inference_permitted']
    assert '/api/fleet/captures' in calls
    lab.journal.profile=lambda name:{'status':'qualified_native_recording'} if name=='concurrency' else None
    assert not asyncio.run(inspect(lab))['inference_permitted']
