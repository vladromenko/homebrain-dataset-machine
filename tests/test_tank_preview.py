"""The common camera button forwards only to the existing native camera boundary."""
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab.studio_preview import install


def test_tank_preview_is_post_only_and_proxies_exact_native_camera_path():
    calls=[]
    class Native:
        async def request(self,service,path,body):
            calls.append((service,path,body))
            return {'active':True,'connected':False,'requested':True,'armed':False,'hardware_open':False}
    app=FastAPI();install(app,SimpleNamespace(native=Native()))
    client=TestClient(app)
    assert client.get('/api/lab/v1/tank/preview').status_code==405
    assert calls==[]
    response=client.post('/api/lab/v1/tank/preview',json={})
    assert response.status_code==200
    assert response.json()['connected'] is False
    assert calls==[('explorer','/api/lab/tank/preview',{})]
