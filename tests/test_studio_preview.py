"""Common camera connection reuses native acquisition and cannot enable robot control."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from homebrain.lab.studio_preview import install


def client(native):
    app=FastAPI();install(app,SimpleNamespace(native=native));return TestClient(app)


def test_camera_connection_is_explicit_and_preserves_the_native_response():
    preview={'active':True,'camera_only':True,'torque_enabled':False,'cameras':{'wrist':{'frames_received':12}}}
    native=SimpleNamespace(request=AsyncMock(return_value=preview));web=client(native)
    assert web.get('/api/lab/v1/so101/preview').status_code==405;native.request.assert_not_called()
    assert web.post('/api/lab/v1/so101/preview',json={}).json()==preview
    native.request.assert_awaited_once_with('studio','/api/preview/start',{})


@pytest.mark.parametrize('error,status',[(ValueError('Existing native recording owns cameras'),409),(OSError('Native unavailable'),503)])
def test_native_owner_or_connection_failure_never_falls_back_to_control_or_retries(error,status):
    native=SimpleNamespace(request=AsyncMock(side_effect=error))
    assert client(native).post('/api/lab/v1/so101/preview',json={}).status_code==status
    native.request.assert_awaited_once_with('studio','/api/preview/start',{})
