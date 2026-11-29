"""Authenticated spectator transport for the pinned native MuJoCo Studio viewer."""
import asyncio
import base64
import hashlib
import re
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
    text = text.replace('<head>', '<head><script src="'+PREFIX+kind+'/prefix.js"></script>', 1)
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


async def state_socket(socket, kind, resource, token, browser_auth):
    url = upstream(kind, resource, 'ws')
    if not authenticated(socket, token, browser_auth):
        await socket.close(code=4403)
        return
    await socket.accept(headers=[(key.encode(),value.encode()) for key,value in ISOLATION.items()])
    if resource != 'state':
        await socket.close(code=4001, reason='Camera navigation only; robot control uses the Homebrain lease')
        return
    tasks = []
    try:
        async with connect(url+'?'+socket.url.query, proxy=None, max_size=64*1024*1024) as native:
            tasks = [asyncio.create_task(browser_messages(socket,native)),
                     asyncio.create_task(native_messages(socket,native)),
                     asyncio.create_task(authorization_expiry(socket,token,browser_auth))]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
    except (OSError, ConnectionClosed, WebSocketDisconnect, RuntimeError):
        pass
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        try:
            await socket.close()
        except RuntimeError:
            pass


def install(api, token, browser_auth):
    @api.get(PREFIX+'{kind}/{resource:path}')
    async def viewer(kind: str, resource: str, request: Request):
        return await page(kind,resource,request)

    @api.websocket(PREFIX+'{kind}/{resource}')
    async def stream(socket: WebSocket, kind: str, resource: str):
        await state_socket(socket,kind,resource,token,browser_auth)
