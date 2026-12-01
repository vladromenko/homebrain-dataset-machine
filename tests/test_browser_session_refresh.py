"""Exercise the real HTTP guard without importing native application resources."""
import ast
from http.cookies import SimpleCookie
from pathlib import Path
import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.testclient import TestClient
from homebrain.browser_auth import BrowserAuth, SESSION_TTL, digest, install
from homebrain.lab.journal import Journal


@pytest.fixture
def clock(monkeypatch):
    value = [2_000_000_000.]
    monkeypatch.setattr('homebrain.browser_auth.time.time', lambda: value[0])
    return value


def boundary(tmp_path):
    return BrowserAuth(Journal(tmp_path / 'journal.sqlite'),
                       {'trusted_origins': ['https://homebrain.local:8443'],
                        'lan_origin': 'https://homebrain.local:8443'}, 'administrative-secret')


def session_cookie(auth, secure=True):
    response = auth.session(Response(), secure=secure)
    return SimpleCookie(response.headers['set-cookie'])['homebrain'].value


def guarded_app(auth):
    app = FastAPI()
    source = ast.parse((Path(__file__).parents[1] / 'homebrain/app.py').read_text())
    guard = next(node for node in source.body if isinstance(node, ast.AsyncFunctionDef) and node.name == 'guard')
    scope = {'app': app, 'browser_auth': auth, 'JSONResponse': JSONResponse, '__package__': 'homebrain'}
    exec(compile(ast.Module(body=[guard], type_ignores=[]), 'actual-http-guard', 'exec'), scope)
    app.add_api_route('/private', lambda: {'ok': True})
    install(app, auth)
    return app


def request(cookie, url='https://homebrain.local:8443/private', origin=None):
    from urllib.parse import urlsplit
    parsed = urlsplit(url)
    headers = [(b'host', parsed.netloc.encode()), (b'cookie', ('homebrain=' + cookie).encode())]
    if origin is not None:
        headers.append((b'origin', origin.encode()))
    return Request({'type': 'http', 'scheme': parsed.scheme, 'path': parsed.path,
                    'query_string': b'', 'headers': headers, 'server': (parsed.hostname, parsed.port)})


def test_active_valid_cookie_refreshes_database_cookie_and_survives_restart(tmp_path, clock):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth)
    original_expiry = auth.expires(cookie)
    with TestClient(guarded_app(auth), base_url='https://homebrain.local:8443') as client:
        client.cookies.set('homebrain', cookie, domain='homebrain.local')
        clock[0] += 7 * 3600
        assert 'set-cookie' not in client.get('/private').headers
        clock[0] += 1
        response = client.get('/private')
        assert response.status_code == 200
        renewed = SimpleCookie(response.headers['set-cookie'])['homebrain']
        assert renewed.value == cookie and renewed['max-age'] == str(SESSION_TTL)
        assert renewed['httponly'] and renewed['secure'] and renewed['samesite'] == 'strict'
        assert auth.expires(cookie) == clock[0] + SESSION_TTL
        clock[0] = original_expiry + 1
        assert boundary(tmp_path).authorized('', cookie)
        assert client.get('/private').status_code == 200
        assert 'set-cookie' not in client.get('/private').headers


def test_idle_expired_unknown_and_bearer_only_cannot_restore_a_cookie(tmp_path, clock):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth)
    clock[0] += SESSION_TTL
    with TestClient(guarded_app(auth), base_url='https://homebrain.local:8443') as client:
        client.cookies.set('homebrain', cookie, domain='homebrain.local')
        assert client.get('/private').status_code == 401
        result = client.get('/private', headers={'Authorization': 'Bearer administrative-secret'})
        assert result.status_code == 200 and 'set-cookie' not in result.headers
        assert not auth.authorized('', cookie)
        client.cookies.clear()
        result = client.get('/private', headers={'Authorization': 'Bearer administrative-secret'})
        assert 'set-cookie' not in result.headers
        client.cookies.set('homebrain', 'unknown', domain='homebrain.local')
        assert client.get('/private').status_code == 401


def test_revocation_between_activity_check_and_refresh_is_not_undone(tmp_path, clock, monkeypatch):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth)
    clock[0] += 7 * 3600 + 1
    expires = auth.expires

    def revoked(value):
        expiry = expires(value)
        with auth.journal.db() as db:
            db.execute('DELETE FROM browser_sessions WHERE digest=?', (digest(value),))
        return expiry

    monkeypatch.setattr(auth, 'expires', revoked)
    result = auth.refresh(request(cookie), Response())
    assert 'set-cookie' not in result.headers and expires(cookie) == 0


def test_expiry_while_waiting_for_refresh_transaction_is_not_revived(tmp_path, clock, monkeypatch):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth)
    expiry = auth.expires(cookie)
    times = iter((expiry - 1, expiry))
    monkeypatch.setattr('homebrain.browser_auth.time.time', lambda: next(times))
    result = auth.refresh(request(cookie), Response())
    assert 'set-cookie' not in result.headers
    assert auth.expires(cookie) == expiry


@pytest.mark.parametrize(('url', 'origin'), [
    ('http://homebrain.local:8443/private', None),
    ('https://untrusted.example/private', None),
    ('https://homebrain.local:8443/private', 'https://other.example'),
    ('https://homebrain.local:8443/private', 'null'),
])
def test_untrusted_or_cross_origin_activity_never_renews(tmp_path, clock, url, origin):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth)
    expiry = auth.expires(cookie)
    clock[0] += 7 * 3600 + 1
    result = auth.refresh(request(cookie, url, origin), Response())
    assert 'set-cookie' not in result.headers and auth.expires(cookie) == expiry


def test_new_launcher_session_cookie_is_not_overwritten_by_old_cookie_refresh(tmp_path, clock):
    auth = boundary(tmp_path)
    old = session_cookie(auth)
    expiry = auth.expires(old)
    clock[0] += 7 * 3600 + 1
    response = auth.session(Response(), secure=True)
    issued = response.headers['set-cookie']
    auth.refresh(request(old), response)
    assert response.headers['set-cookie'] == issued and auth.expires(old) == expiry


def test_loopback_expiry_offers_mac_reopen_and_safe_task_retry_without_auth_bypass(tmp_path, clock):
    auth = boundary(tmp_path)
    cookie = session_cookie(auth, secure=False)
    clock[0] += SESSION_TTL
    with TestClient(guarded_app(auth), base_url='http://127.0.0.1:18490') as client:
        client.cookies.set('homebrain', cookie, domain='127.0.0.1')
        destination = '/lab?project=smart-swarm&task=component-pilot-1'
        page = client.get('/pair', params={'return_to': destination})
        assert page.status_code == 200 and 'Open the installed Homebrain app again' in page.text
        assert 'name="code"' not in page.text and '<form' not in page.text
        assert 'href="/lab?project=smart-swarm&amp;task=component-pilot-1"' in page.text
        assert 'set-cookie' not in page.headers and client.get('/private').status_code == 401
        assert client.post('/pair', data={'code': auth.issue_pairing()['code']}).status_code == 403
        fresh = session_cookie(auth, secure=False)
        client.cookies.set('homebrain', fresh, domain='127.0.0.1')
        assert client.get('/pair', params={'return_to': destination}, follow_redirects=False).headers['location'] == destination
        clock[0] += 7 * 3600 + 1
        renewed = SimpleCookie(client.get('/private').headers['set-cookie'])['homebrain']
        assert renewed['httponly'] and not renewed['secure'] and renewed['samesite'] == 'strict'


@pytest.mark.parametrize('destination', ['//external.example/lab', '/other', '/lab?task=" onfocus="bad'])
def test_loopback_retry_is_local_and_html_escaped(tmp_path, destination):
    auth = boundary(tmp_path)
    with TestClient(guarded_app(auth), base_url='http://127.0.0.1:18490') as client:
        page = client.get('/pair', params={'return_to': destination})
        assert 'href="//' not in page.text and 'href="/other"' not in page.text
        assert 'task=" onfocus=' not in page.text
        assert 'set-cookie' not in page.headers
