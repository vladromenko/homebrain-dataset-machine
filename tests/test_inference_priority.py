"""Owned inference yields before an explicit native transition and stays yielded."""
import asyncio
from types import SimpleNamespace
import sys
from homebrain.process import start, stop, identity
from homebrain.lab.workload import yield_inference, inspect


def test_native_yield_blocks_model_restart_during_transition(tmp_path,monkeypatch):
    profiles = {}
    def profile(key,value=None):
        if value is not None: profiles[key]=value
        return profiles.get(key)
    async def request(service,path):
        if service=='studio': return {'recording':{},'teleoperation':{},'jobs':[]}
        return {'armed':False,'session':{'thread_active':False},'recording':{'thread_active':False}}
    lab = SimpleNamespace(config={'runtime':str(tmp_path),'min_available_gb':8},native=SimpleNamespace(request=request),
                          journal=SimpleNamespace(profile=profile,unresolved=lambda:[]))
    monkeypatch.setattr('homebrain.lab.workload.psutil.virtual_memory',lambda:SimpleNamespace(available=16*2**30))
    asyncio.run(yield_inference(lab))
    state = asyncio.run(inspect(lab))
    assert state['profile']=='Native transition' and not state['inference_permitted']
def test_native_yield_stops_only_identity_owned_inference(tmp_path):
    config = {'runtime':str(tmp_path)}
    profiles = {}
    lab = SimpleNamespace(config=config,journal=SimpleNamespace(profile=lambda key,value:profiles.update({key:value})))
    try:
        start('model',[sys.executable,'-c','import time; time.sleep(30)'],config)
        assert identity(tmp_path/'model.json')
        asyncio.run(yield_inference(lab))
        assert identity(tmp_path/'model.json') is None
        assert profiles['native_compute_grace']['until']>0
    finally:
        stop(config,'model')


def test_opening_or_reclaiming_simulation_yields_models_without_a_physical_transition(tmp_path,monkeypatch):
    from unittest.mock import Mock
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from homebrain.lab.observations import install
    async def request(service,path,body=None):
        if service=='studio':return {'recording':{},'teleoperation':{}}
        if path=='/api/health':return {'armed':False,'session':{'thread_active':False}}
        return {'world_id':'a'*32,'owner':'same-native-owner'}
    lab=SimpleNamespace(config={'runtime':str(tmp_path)},native=SimpleNamespace(request=request),
        journal=SimpleNamespace(profile=Mock(),event=Mock()))
    stopped=[];monkeypatch.setattr('homebrain.process.stop',lambda _config,name:stopped.append(name))
    monkeypatch.setattr('homebrain.process.identity',lambda _:None)
    app=FastAPI();install(app,lab)
    with TestClient(app) as client:
        for kind in ('individual','shared'):
            for _ in range(2):
                response=client.post('/api/lab/v1/simulation/'+kind,json={'command':'start'})
                assert response.status_code==200 and response.json()['owner']=='same-native-owner'
    assert stopped==['perception','model']*4
    lab.journal.profile.assert_not_called()


