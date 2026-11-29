"""Authenticated spectator transport for the pinned native MuJoCo Studio viewer."""
import asyncio
import base64
import hashlib
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

# Installed Explorer drop-in reserves 8036; 8031 belongs to the existing observation relay.
PORTS = {'individual':8036, 'shared':8039}
PREFIX = '/lab/viewer/'
ISOLATION = {'Cross-Origin-Opener-Policy':'same-origin',
             'Cross-Origin-Embedder-Policy':'require-corp',
             'Cross-Origin-Resource-Policy':'same-origin'}
SHIM = Path(__file__).parents[1]/'static/simulation-viewer.js'
READINESS = {}


def ready_event(kind, instance):
    upstream(kind,'')
    if not re.fullmatch(r'[a-zA-Z0-9-]{16,64}',instance):
        raise HTTPException(422,'Invalid native viewer instance')
    stale=[key for key,row in READINESS.items() if time.monotonic()-row['created']>180]
    for key in stale:READINESS.pop(key,None)
    key=(kind,instance)
    if key not in READINESS:
        if len(READINESS)>=64:raise HTTPException(429,'Native viewer capacity reached')
        READINESS[key]={'created':time.monotonic(),'event':asyncio.Event()}
    return READINESS[key]['event']


async def await_camera_seed(socket,kind,token,browser_auth):
    event=ready_event(kind,socket.query_params.get('hb_view',''))
    deadline=time.monotonic()+180
    while not event.is_set() and time.monotonic()<deadline and authenticated(socket,token,browser_auth):
        try:await asyncio.wait_for(event.wait(),1)
        except TimeoutError:pass
    return event.is_set() and authenticated(socket,token,browser_auth)


def upstream(kind, resource, scheme='http'):
    if kind not in PORTS:
        raise HTTPException(404)
    if '..' in resource or not re.fullmatch(r'[A-Za-z0-9_./\[\]-]*', resource):
        raise HTTPException(404)
    return f'{scheme}://127.0.0.1:{PORTS[kind]}/'+resource


def index(content, kind):
    text = content.decode('utf-8')
    hashes = ["'sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()+"'"
              for script in re.findall(r'<script>(.*?)</script>', text, re.S)]
    runtime='<script async src="web_client.js"></script>'
    if runtime not in text:raise HTTPException(503,'Native viewer document differs from pinned Studio4.0.1')
    text = text.replace(runtime,'<script src="'+PREFIX+kind+'/prefix.js"></script>'+runtime,1)
    # Pinned Emscripten embind creates JS function wrappers. Permit this only in the viewer document.
    context = base64.b64encode(hashlib.sha256(b'event.preventDefault()').digest()).decode()
    policy = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval' 'unsafe-hashes' 'sha256-"+context+"' "+' '.join(hashes)
    policy += "; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'self'"
    return text.encode(), policy


async def page(kind, resource, request):
    url = upstream(kind, resource)
    if resource == 'prefix.js':
        return Response(SHIM.read_bytes(), media_type='text/javascript', headers=ISOLATION)
    if resource in ('ui', 'state', 'drop'):
        raise HTTPException(404)
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=10) as client:
            result = await client.get(url, params=request.query_params.multi_items())
    except httpx.HTTPError as error:
        raise HTTPException(503, 'Open simulation before opening its native viewer') from error
    content, headers = result.content, dict(ISOLATION)
    if resource in ('', 'index.html') and result.status_code == 200:
        content, headers['Content-Security-Policy'] = index(content, kind)
    return Response(content, status_code=result.status_code, headers=headers,
                    media_type=result.headers.get('content-type', 'application/octet-stream'))


def authenticated(socket, token, browser_auth):
    import secrets
    expected = str(socket.url).replace('wss://','https://').replace('ws://','http://').split(PREFIX)[0]
    cookie = socket.cookies.get('homebrain','')
    trusted = browser_auth.trusted(socket.url) if browser_auth else urlsplit(expected).hostname in ('localhost','127.0.0.1','testserver')
    allowed = browser_auth.authorized('',cookie) if browser_auth else secrets.compare_digest(cookie,token)
    return trusted and allowed and socket.headers.get('origin') == expected


async def browser_messages(socket, native):
    while True:
        message = await socket.receive()
        if message['type'] == 'websocket.disconnect':
            return
        if message.get('text') in ('state_ack','heartbeat'):
            await native.send(message['text'])
        # Control takeover, UI events, camera perturbations and model uploads never cross this boundary.


async def native_messages(socket, native):
    async for message in native:
        if isinstance(message, bytes):
            await socket.send_bytes(message)
        else:
            await socket.send_text(message)


async def authorization_expiry(socket, token, browser_auth):
    while authenticated(socket, token, browser_auth):
        await asyncio.sleep(1)


async def reject_viewer_input(socket):
    try:
        await socket.accept(headers=[(key.encode(),value.encode()) for key,value in ISOLATION.items()])
        await socket.close(code=4001,reason='Camera navigation only; robot control uses the Homebrain lease')
    except (OSError,RuntimeError):
        pass
    except AttributeError as error:
        # Uvicorn's legacy websocket close can race an already-expired opening handshake.
        if error.name!='transfer_data_task':raise


async def state_socket(socket, kind, resource, token, browser_auth):
    url = upstream(kind, resource, 'ws')
    if not authenticated(socket, token, browser_auth):
        await socket.close(code=4403)
        return
    if resource=='ui' and not await await_camera_seed(socket,kind,token,browser_auth):
        await socket.close(code=4403)
        return
    if resource != 'state':
        await reject_viewer_input(socket)
        return
    await socket.accept(headers=[(key.encode(),value.encode()) for key,value in ISOLATION.items()])
    try:
        async with connect(url+'?'+socket.url.query, proxy=None, max_size=64*1024*1024,close_timeout=1) as native:
            await relay_state(socket,native,token,browser_auth)
    except (OSError, ConnectionClosed, WebSocketDisconnect, RuntimeError):
        pass
    finally:
        try:
            await socket.close()
        except RuntimeError:
            pass


async def relay_state(socket,native,token,browser_auth):
    tasks=[asyncio.create_task(browser_messages(socket,native)),
           asyncio.create_task(native_messages(socket,native)),
           asyncio.create_task(authorization_expiry(socket,token,browser_auth))]
    try:
        done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for task in done:task.result()
    finally:
        for task in tasks:task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)


def install(api, token, browser_auth):
    @api.post(PREFIX+'{kind}/ready')
    async def ready(kind: str, instance: str):
        ready_event(kind,instance).set()
        return {'state':'native_model_and_live_state_initialized','scope':'camera_only'}

    @api.get(PREFIX+'{kind}/{resource:path}')
    async def viewer(kind: str, resource: str, request: Request):
        return await page(kind,resource,request)

    @api.websocket(PREFIX+'{kind}/{resource}')
    async def stream(socket: WebSocket, kind: str, resource: str):
        await state_socket(socket,kind,resource,token,browser_auth)
