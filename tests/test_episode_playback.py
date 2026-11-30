"""Playback forwards only catalog identities and native byte ranges, never commands."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import httpx
import pytest
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from homebrain.lab import episode_playback as playback


@pytest.mark.parametrize('value',['../calibration','not-an-episode','a'*31,'g'*32])
def test_untrusted_paths_cannot_address_native_files(value):
    with pytest.raises(HTTPException):playback.identity(value)


def test_routes_use_fixed_native_receipts_and_bounded_windows():
    native=SimpleNamespace(request=AsyncMock(return_value={'read_only':True}))
    app=FastAPI();playback.install(app,SimpleNamespace(native=native));client=TestClient(app)
    ident='a'*32
    assert client.get(f'/api/lab/v1/explorer-episodes/{ident}').json()=={'read_only':True}
    native.request.assert_awaited_with('explorer','/api/lab/episodes/'+ident)
    assert client.get(f'/api/lab/v1/explorer-episodes/{ident}/samples?offset=3&limit=2').status_code==200
    native.request.assert_awaited_with('explorer',f'/api/lab/episodes/{ident}/samples?offset=3&limit=2')
    count=native.request.await_count
    for query in ('offset=-1','limit=241','limit=0'):
        assert client.get(f'/api/lab/v1/explorer-episodes/{ident}/samples?{query}').status_code==422
    assert native.request.await_count==count


def test_shared_group_routes_are_read_only_native_identities():
    native=SimpleNamespace(request=AsyncMock(return_value={'records':[],'read_only':True}))
    app=FastAPI();playback.install(app,SimpleNamespace(native=native));client=TestClient(app);ident='b'*32
    assert client.get('/api/lab/v1/explorer-shared-episodes').status_code==200
    native.request.assert_awaited_with('explorer','/api/lab/shared-episodes')
    assert client.get('/api/lab/v1/explorer-shared-episodes/'+ident).status_code==200
    native.request.assert_awaited_with('explorer','/api/lab/shared-episodes/'+ident)
    count=native.request.await_count
    assert client.get('/api/lab/v1/explorer-shared-episodes/not-an-id').status_code==404
    assert client.post('/api/lab/v1/explorer-shared-episodes/'+ident,json={}).status_code==405
    assert native.request.await_count==count


def test_video_range_is_preserved_and_stream_closed_without_whole_video_buffering():
    async def run():
        class RangeStream(httpx.AsyncByteStream):
            async def __aiter__(self):yield b'0123456789'
        def upstream(request):
            assert request.url==httpx.URL('http://127.0.0.1:8030/api/episodes/'+'b'*32+'/video')
            assert request.headers['range']=='bytes=10-19'
            return httpx.Response(206,stream=RangeStream(),headers={'content-range':'bytes 10-19/100','accept-ranges':'bytes'})
        async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
            lab=SimpleNamespace(native=SimpleNamespace(client=client,origins={'explorer':'http://127.0.0.1:8030'}))
            response=await playback.video(lab,'b'*32,SimpleNamespace(headers={'range':'bytes=10-19'}))
            assert response.status_code==206 and response.headers['content-range']=='bytes 10-19/100'
            assert b''.join([chunk async for chunk in response.body_iterator])==b'0123456789'
            await response.background()
            with pytest.raises(HTTPException):await playback.video(lab,'b'*32,SimpleNamespace(headers={'range':'bytes=0-9,20-29'}))
    asyncio.run(run())
