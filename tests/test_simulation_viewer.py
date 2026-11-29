"""Viewer transport cannot acquire control, upload models or escape fixed native ports."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from homebrain.lab import simulation_viewer as viewer


def test_only_fixed_simulation_ports_and_safe_static_paths():
    assert viewer.upstream('shared','model') == 'http://127.0.0.1:8039/model'
    for kind,resource in [('physical','model'),('individual','../config.local.json'),('shared','http://localhost'),('shared','%2e%2e')]:
        with pytest.raises(HTTPException):
            viewer.upstream(kind,resource)


def test_model_chunks_and_content_hash_are_forwarded_without_reinterpretation(monkeypatch):
    pairs=[('crc32','123'),('total_bytes',''),('offset_bytes','2048'),('size_bytes','4096')]
    response=httpx.Response(200,content=b'\x00\xffnative-model',headers={'content-type':'application/octet-stream'})
    get=AsyncMock(return_value=response)
    client=AsyncMock();client.get=get
    factory=Mock();factory.return_value.__aenter__=AsyncMock(return_value=client)
    factory.return_value.__aexit__=AsyncMock(return_value=False)
    monkeypatch.setattr(viewer.httpx,'AsyncClient',factory)
    result=asyncio.run(viewer.page('individual','model',SimpleNamespace(query_params=SimpleNamespace(multi_items=lambda:pairs))))
    get.assert_awaited_once_with('http://127.0.0.1:8036/model',params=pairs)
    assert result.body==b'\x00\xffnative-model'


def test_native_script_is_unchanged_and_csp_hashes_it():
    import hashlib,base64
    original=b'<html><head></head><script>var Module={};</script></html>'
    body,policy=viewer.index(original,'shared')
    assert b'<script>var Module={};</script>' in body
    assert b'/lab/viewer/shared/prefix.js' in body
    digest=base64.b64encode(hashlib.sha256(b'var Module={};').digest()).decode()
    assert "'sha256-"+digest+"'" in policy and "frame-ancestors 'self'" in policy
    assert "'unsafe-inline'" not in policy.split('script-src')[1].split(';')[0]
    assert "'unsafe-eval'" in policy


def test_browser_can_acknowledge_state_but_cannot_send_control_or_camera_commands():
    packets=[{'type':'websocket.receive','text':text} for text in ('request_control','force_control','max_spectators=32','heartbeat','state_ack')]
    packets += [{'type':'websocket.receive','bytes':b'camera-or-perturb'}, {'type':'websocket.disconnect'}]
    socket=SimpleNamespace(receive=AsyncMock(side_effect=packets));native=SimpleNamespace(send=AsyncMock())
    asyncio.run(viewer.browser_messages(socket,native))
    assert [call.args[0] for call in native.send.await_args_list]==['heartbeat','state_ack']


def test_socket_rejects_cross_origin_and_unauthenticated_without_upstream(monkeypatch):
    from starlette.datastructures import URL
    connection=Mock(side_effect=AssertionError('No native connection permitted'))
    monkeypatch.setattr(viewer,'connect',connection)
    for cookie,origin in [('','http://localhost'),('secret','https://evil.example')]:
        socket=SimpleNamespace(url=URL('ws://localhost/lab/viewer/individual/state'),cookies={'homebrain':cookie},
                               headers={'origin':origin},close=AsyncMock(),accept=AsyncMock())
        asyncio.run(viewer.state_socket(socket,'individual','state','secret',None))
        socket.close.assert_awaited_once_with(code=4403);socket.accept.assert_not_awaited()
    connection.assert_not_called()


@pytest.mark.parametrize('resource',['ui','drop'])
def test_authenticated_viewer_cannot_open_ui_or_drop_socket(resource,monkeypatch):
    from starlette.datastructures import URL
    connection=Mock(side_effect=AssertionError('Control-capable upstream was opened'))
    monkeypatch.setattr(viewer,'connect',connection)
    socket=SimpleNamespace(url=URL('ws://localhost/lab/viewer/individual/'+resource),cookies={'homebrain':'secret'},
                           headers={'origin':'http://localhost'},close=AsyncMock(),accept=AsyncMock())
    asyncio.run(viewer.state_socket(socket,'individual',resource,'secret',None))
    assert socket.close.await_args.kwargs['code']==4001
    connection.assert_not_called()


def test_deployed_boundary_is_authenticated_and_parent_supports_isolation():
    from homebrain.app import app,TOKEN
    client=TestClient(app)
    assert client.get('/lab/viewer/individual/prefix.js').status_code==401
    response=client.get('/lab/viewer/individual/prefix.js',headers={'Authorization':'Bearer '+TOKEN})
    assert response.status_code==200 and b'NativeSocket' in response.content
    for path in ('/lab','/lab/viewer/individual/prefix.js'):
        response=client.get(path,headers={'Authorization':'Bearer '+TOKEN})
        assert response.headers['cross-origin-opener-policy']=='same-origin'
        assert response.headers['cross-origin-embedder-policy']=='require-corp'
    assert "'unsafe-eval'" not in client.get('/lab').headers['content-security-policy']
