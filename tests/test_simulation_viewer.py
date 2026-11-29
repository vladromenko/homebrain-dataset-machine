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
    original=b'<html><head></head><script>var Module={};</script><script async src="web_client.js"></script></html>'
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
                           headers={'origin':'http://localhost'},query_params={'hb_view':'test-viewer-instance-1'},close=AsyncMock(),accept=AsyncMock())
    viewer.ready_event('individual','test-viewer-instance-1').set()
    asyncio.run(viewer.state_socket(socket,'individual',resource,'secret',None))
    assert socket.close.await_args.kwargs['code']==4001
    connection.assert_not_called()


def test_ui_rejection_waits_for_real_model_and_live_state_camera_seed(monkeypatch):
    from starlette.datastructures import URL
    async def scenario():
        instance='test-viewer-camera-seed';viewer.READINESS.clear()
        socket=SimpleNamespace(url=URL('ws://localhost/lab/viewer/shared/ui'),cookies={'homebrain':'secret'},
            headers={'origin':'http://localhost'},query_params={'hb_view':instance},close=AsyncMock(),accept=AsyncMock())
        connection=Mock(side_effect=AssertionError('Native UI transport must stay closed'))
        monkeypatch.setattr(viewer,'connect',connection)
        task=asyncio.create_task(viewer.state_socket(socket,'shared','ui','secret',None))
        await asyncio.sleep(0);socket.accept.assert_not_awaited()
        viewer.ready_event('shared',instance).set();await task
        assert socket.close.await_args.kwargs['code']==4001
        connection.assert_not_called()
    asyncio.run(scenario())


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


CAMERA_BOOTSTRAP_TEST = r'''
import vm from 'node:vm';import fs from 'node:fs';import assert from 'node:assert/strict';
const requests=[],frames=[];
const preference=process.argv[2],storage=new Map();if(preference&&preference!=='unavailable')storage.set('mjwv_fps_cap',preference);
class Socket{constructor(url){this.url=url;this.handlers={};}addEventListener(name,fn){this.handlers[name]=fn;}}
const module={parseModelBuffer:()=>42,onRuntimeInitialized:async()=>{module.initialized=true;}};
const context={URL,Request,crypto:{randomUUID:()=> 'test-renderer-instance-123'},
 document:{currentScript:{src:'http://localhost/lab/viewer/shared/prefix.js'}},
 location:{href:'http://localhost/lab/viewer/shared/',host:'localhost'},
 fetch:(url,options)=>{requests.push({url,options});return Promise.resolve({ok:true});},
 WebSocket:Socket,Module:module,requestAnimationFrame:fn=>frames.push(fn)};
context.localStorage={getItem:key=>{if(preference==='unavailable')throw Error('Blocked');return storage.get(key)??null;},setItem:(key,value)=>storage.set(key,value)};
context.window=context;vm.createContext(context);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
assert.equal(storage.get('mjwv_fps_cap'),preference==='unavailable'?undefined:preference||'30');
await module.onRuntimeInitialized();assert(module.initialized);
const socket=new context.WebSocket('ws://localhost/state?sid=fixture');
assert(socket.url.includes('/lab/viewer/shared/state?'));assert(socket.url.includes('hb_view=test-renderer-instance-123'));
socket.handlers.message({data:new Uint8Array([1])});assert.equal(requests.length,0);
assert.equal(module.parseModelBuffer(1,2),42);assert(context.__homebrainNativeViewer.modelParsed);
socket.handlers.message({data:new Uint8Array([2])});assert.equal(requests.length,0);
for(let index=0;index<3;index++){frames.shift()();assert.equal(requests.length,0);}frames.shift()();
assert.equal(requests.length,1);assert.equal(requests[0].options.method,'POST');
assert.equal(requests[0].url,'/lab/viewer/shared/ready?instance=test-renderer-instance-123');
assert.equal(context.__homebrainNativeViewer.liveStateAfterParse,1);
'''


@pytest.mark.parametrize('preference',[None,'120','0','unavailable'])
def test_pinned_module_bootstrap_waits_for_post_parse_live_state_and_render_frames(preference):
    import subprocess
    result=subprocess.run(['node','--input-type=module','-e',CAMERA_BOOTSTRAP_TEST,str(viewer.SHIM),*([preference] if preference else [])],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_expired_visual_handshake_is_cleaned_without_masking_unknown_attribute_errors():
    socket=SimpleNamespace(accept=AsyncMock(),close=AsyncMock(side_effect=AttributeError(name='transfer_data_task')))
    asyncio.run(viewer.reject_viewer_input(socket))
    socket.close=AsyncMock(side_effect=AttributeError(name='unrelated_field'))
    with pytest.raises(AttributeError):asyncio.run(viewer.reject_viewer_input(socket))


def test_state_stream_readers_are_cancelled_before_native_context_closes(monkeypatch):
    from starlette.datastructures import URL
    async def scenario():
        cancelled=[]
        async def browser_disconnected(*_):await asyncio.sleep(0)
        async def pending(*_):
            try:await asyncio.Event().wait()
            finally:cancelled.append(True)
        class Connection:
            async def __aenter__(self):return object()
            async def __aexit__(self,*_):assert len(cancelled)==2,'Pending readers outlived native teardown'
        monkeypatch.setattr(viewer,'browser_messages',browser_disconnected)
        monkeypatch.setattr(viewer,'native_messages',pending);monkeypatch.setattr(viewer,'authorization_expiry',pending)
        connect=Mock(return_value=Connection());monkeypatch.setattr(viewer,'connect',connect)
        socket=SimpleNamespace(url=URL('ws://localhost/lab/viewer/individual/state?sid=fixture'),cookies={'homebrain':'secret'},
            headers={'origin':'http://localhost'},accept=AsyncMock(),close=AsyncMock())
        await viewer.state_socket(socket,'individual','state','secret',None)
        assert connect.call_args.kwargs['close_timeout']==1
    asyncio.run(scenario())
