"""Recovery cannot address arbitrary paths, crop counts or physical command endpoints."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab.capture_recovery import install


def test_recovery_uses_only_the_fixed_native_job_boundary_and_source_identity():
    native=SimpleNamespace(request=AsyncMock(return_value={'job_id':'b'*32}))
    app=FastAPI();install(app,SimpleNamespace(native=native));client=TestClient(app);ident='a'*32
    value={'kind':'shared','capture_id':ident,'actor':'codex_agent'}
    assert client.post('/api/lab/v1/simulation-recovery',json=value).status_code==200
    native.request.assert_awaited_with('explorer','/api/lab/simulation-recovery',value)
    calls=native.request.await_count
    for body in ({**value,'kind':'real'},{**value,'capture_id':'../outside'},{**value,'maximum_frames':1}):
        assert client.post('/api/lab/v1/simulation-recovery',json=body).status_code==422
    assert native.request.await_count==calls


def test_native_recovery_rejections_keep_the_actual_reason():
    native=SimpleNamespace(request=AsyncMock(side_effect=ValueError('Close native simulations')))
    app=FastAPI();install(app,SimpleNamespace(native=native));client=TestClient(app)
    result=client.post('/api/lab/v1/simulation-recovery',json={'kind':'individual','capture_id':'a'*32})
    assert result.status_code==409 and result.json()['detail']=='Close native simulations'
