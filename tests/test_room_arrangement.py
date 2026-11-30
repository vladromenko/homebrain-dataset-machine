"""Fixed native proxy and typed data boundaries; no hardware qualification."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab import room_arrangement


def client():
    native=SimpleNamespace(request=AsyncMock(return_value={'arrangement_sha256':'a'*64,'objects':[]}))
    lab=SimpleNamespace(native=native,journal=SimpleNamespace(event=Mock()))
    app=FastAPI();room_arrangement.install(app,lab)
    return TestClient(app),lab


def test_read_and_save_use_only_existing_fixed_native_data_interface():
    api,lab=client();assert api.get('/api/lab/v1/private-room/arrangement').status_code==200
    lab.native.request.assert_awaited_once_with('explorer','/api/lab/private-room/arrangement',None)
    body={'expected_sha256':'b'*64,'objects':[],'actor':'codex_agent'}
    assert api.post('/api/lab/v1/private-room/arrangement',json=body).status_code==200
    lab.native.request.assert_awaited_with('explorer','/api/lab/private-room/arrangement',body)
    assert lab.journal.event.call_args.args[3]['loaded_world_modified'] is False
    assert lab.journal.event.call_args.args[3]['actor']=='codex_agent'


@pytest.mark.parametrize('extra',[{'actor':'invented'},{'expected_sha256':'../private'},{'command':'start'},{'objects':[{}]*65}])
def test_bad_schema_never_reaches_native(extra):
    api,lab=client();body={'expected_sha256':'b'*64,'objects':[],**extra}
    assert api.post('/api/lab/v1/private-room/arrangement',json=body).status_code==422
    lab.native.request.assert_not_awaited();lab.journal.event.assert_not_called()


def test_native_conflict_is_visible_and_not_retried_or_journaled_as_save():
    api,lab=client();lab.native.request.side_effect=ValueError('Arrangement changed on another screen')
    result=api.post('/api/lab/v1/private-room/arrangement',json={'expected_sha256':'b'*64,'objects':[]})
    assert result.status_code==409 and 'another screen' in result.json()['detail']
    assert lab.native.request.await_count==1;lab.journal.event.assert_not_called()
