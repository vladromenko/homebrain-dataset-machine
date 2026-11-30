"""Fixed-origin noVNC assets and same-origin, expiring authenticated RFB transport."""
import asyncio
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException, WebSocketDisconnect
from fastapi.responses import Response
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
from ..simulation_viewer import ISOLATION

PREFIX='/lab/rviz/'
STATIC=Path(__file__).parents[2]/'static'
POLICY="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'self'"


def upstream(resource, scheme='http'):
    if not re.fullmatch(r'(core|vendor)/[A-Za-z0-9_./-]+',resource) or '..' in resource:
        raise HTTPException(404)
    return scheme+'://127.0.0.1:6087/'+resource


async def page(resource, manager):
    headers={**ISOLATION,'Content-Security-Policy':POLICY}
    if resource in ('','rviz.js'):
        name='rviz.html' if resource=='' else resource
        return Response((STATIC/name).read_bytes(),media_type='text/html' if resource=='' else 'text/javascript',headers=headers)
    url=upstream(resource)
    if not manager.active():raise HTTPException(503,'Open RViz before loading its remote-view assets')
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=5) as client:result=await client.get(url)
    except httpx.HTTPError as error:raise HTTPException(503,'The owned RViz transport is not ready') from error
    return Response(result.content,status_code=result.status_code,media_type=result.headers.get('content-type'),headers=headers)


def authorized(socket, token, browser_auth):
    parsed=urlsplit(str(socket.url))
    origin=parsed.scheme.replace('wss','https').replace('ws','http')+'://'+parsed.netloc
    cookie=socket.cookies.get('homebrain','')
    trusted=browser_auth.trusted(socket.url) if browser_auth else parsed.hostname in ('localhost','127.0.0.1','testserver')
    valid=browser_auth.authorized('',cookie) if browser_auth else secrets.compare_digest(cookie,token)
    return trusted and valid and socket.headers.get('origin')==origin


async def browser_messages(socket, native):
    while True:
        message=await socket.receive()
        if message['type']=='websocket.disconnect':return
        if message.get('bytes') is None:raise ValueError('The native RFB transport accepts binary messages only')
        await native.send(message['bytes'])


async def native_messages(socket, native):
    async for message in native:
        if not isinstance(message,bytes):raise ValueError('Unexpected text from native RFB transport')
        await socket.send_bytes(message)


async def expiry(socket, manager, token, browser_auth):
    session=socket.query_params.get('session')
    while authorized(socket,token,browser_auth) and manager.active() and manager.status().get('session_id')==session:
        manager.touch();await asyncio.sleep(1)


async def relay(socket, native, manager, token, browser_auth):
    tasks=[asyncio.create_task(browser_messages(socket,native)),asyncio.create_task(native_messages(socket,native)),
        asyncio.create_task(expiry(socket,manager,token,browser_auth))]
    try:
        done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for task in done:task.result()
    finally:
        for task in tasks:task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)


async def stream(socket, manager, token, browser_auth):
    if not authorized(socket,token,browser_auth) or not manager.active() or socket.query_params.get('session')!=manager.status().get('session_id'):
        await socket.close(code=4403);return
    await socket.accept()
    try:
        async with connect('ws://127.0.0.1:6087/websockify',proxy=None,max_size=16*1024*1024,close_timeout=1) as native:
            await relay(socket,native,manager,token,browser_auth)
    except (OSError,ConnectionClosed,WebSocketDisconnect,RuntimeError,ValueError):pass
    finally:
        try:await socket.close()
        except RuntimeError:pass
