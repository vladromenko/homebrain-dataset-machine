"""Authentication checks are isolated from app imports and all native transports."""
import asyncio
import time
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import Response
from homebrain.browser_auth import BrowserAuth, install
from homebrain.lab.journal import Journal


def boundary(tmp_path):
    config = {'lan_origin':'https://homebrain.local:8443', 'trusted_origins':['https://homebrain.local:8443']}
    return BrowserAuth(Journal(tmp_path/'journal.sqlite'), config, 'administrative-secret')


def test_pairing_is_single_use_and_sessions_survive_restart(tmp_path):
    auth = boundary(tmp_path)
    code = auth.issue_pairing()['code']
    auth.consume_pairing(code, 'device')
    with pytest.raises(HTTPException):
        auth.consume_pairing(code, 'device')
    response = auth.session(Response(), secure=True)
    cookie = response.headers['set-cookie']
    assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=strict' in cookie
    value = cookie.split(';')[0].split('=',1)[1]
    assert boundary(tmp_path).authorized('', value)
    assert not auth.authorized('', 'administrative-secret')
    assert auth.authorized('Bearer administrative-secret', '')
    assert not auth.authorized('', 'unknown')


def test_pairing_rate_limit_and_expiry(tmp_path):
    auth = boundary(tmp_path)
    for _ in range(5):
        with pytest.raises(HTTPException): auth.consume_pairing('wrong', 'device')
    code = auth.issue_pairing()['code']
    with pytest.raises(HTTPException): auth.consume_pairing(code, 'device')
    with auth.journal.db() as db:
        db.execute('UPDATE device_pairings SET expires=?', (time.time()-1,))
    with pytest.raises(HTTPException): auth.consume_pairing(code, 'other-device')


def test_exact_trusted_https_origin_and_pair_post(tmp_path):
    auth = boundary(tmp_path)
    assert auth.trusted('wss://homebrain.local:8443/api/lab/v1/control/a')
    assert not auth.trusted('https://homebrain.local.evil:8443/lab')
    assert not auth.trusted('http://homebrain.local:8443/lab')
    assert not auth.trusted('https://192.168.0.168:8443/lab')
    app = FastAPI()
    install(app, auth)
    code = auth.issue_pairing()['code']
    with TestClient(app, base_url='https://homebrain.local:8443') as client:
        result = client.post('/pair', data={'code':code}, follow_redirects=False)
        assert result.status_code == 303 and 'Secure' in result.headers['set-cookie']
        assert 'code' not in result.headers['location']
        assert client.post('/pair', data={'code':code}).status_code == 401
