"""Short-lived pairing and independent, durable browser sessions behind trusted TLS."""
import hashlib
import html
import secrets
import time
from urllib.parse import urlsplit
from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def return_path(value):
    text = str(value)
    if len(text) > 2048 or any(ord(char) < 32 for char in text):
        return '/lab'
    try:
        parsed = urlsplit(text)
    except ValueError:
        return '/lab'
    if parsed.scheme or parsed.netloc or parsed.path not in ('/lab', '/station'):
        return '/lab'
    return parsed.path + ('?' + parsed.query if parsed.query else '')


class BrowserAuth:
    def __init__(self, journal, config, administrative_token):
        self.journal, self.config, self.token = journal, config, administrative_token
        with journal.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS browser_sessions(digest TEXT PRIMARY KEY, expires REAL);
                CREATE TABLE IF NOT EXISTS device_pairings(digest TEXT PRIMARY KEY, expires REAL);
                CREATE TABLE IF NOT EXISTS pairing_failures(client TEXT, created REAL);
            ''')

    def authorized(self, header, cookie):
        if header and secrets.compare_digest(header.removeprefix('Bearer '), self.token):
            return True
        return self.expires(cookie) > time.time()

    def expires(self, cookie):
        with self.journal.db() as db:
            row = db.execute('SELECT expires FROM browser_sessions WHERE digest=?', (digest(cookie),)).fetchone()
        return row['expires'] if row else 0

    def session(self, response, secure):
        value = secrets.token_urlsafe(32)
        with self.journal.db() as db:
            db.execute('DELETE FROM browser_sessions WHERE expires<?', (time.time(),))
            db.execute('INSERT INTO browser_sessions VALUES(?,?)', (digest(value), time.time()+28800))
        response.set_cookie('homebrain', value, httponly=True, secure=secure, samesite='strict', max_age=28800)
        return response

    def issue_pairing(self):
        origin = self.config.get('lan_origin', '')
        if not origin.startswith('https://'):
            raise HTTPException(409, 'The trusted local HTTPS entry has not been configured.')
        code = ''.join(secrets.choice('0123456789') for _ in range(8))
        with self.journal.db() as db:
            db.execute('DELETE FROM device_pairings WHERE expires<?', (time.time(),))
            db.execute('INSERT INTO device_pairings VALUES(?,?)', (digest(code), time.time()+180))
        return {'code': code, 'expires_in_s': 180, 'url': origin+'/pair'}

    def consume_pairing(self, code, client):
        now = time.time()
        with self.journal.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM pairing_failures WHERE created<?', (now-180,))
            count = db.execute('SELECT COUNT(*) FROM pairing_failures WHERE client=?', (client,)).fetchone()[0]
            row = db.execute('SELECT expires FROM device_pairings WHERE digest=?', (digest(code),)).fetchone()
            if count >= 5 or not row or row['expires'] < now:
                db.execute('INSERT INTO pairing_failures VALUES(?,?)', (client, now))
                accepted = False
            else:
                db.execute('DELETE FROM device_pairings WHERE digest=?', (digest(code),))
                accepted = True
        if not accepted:
            raise HTTPException(401, 'Pairing code expired or invalid. Request a new code on your connected Mac.')

    def trusted(self, url):
        parsed = urlsplit(str(url))
        if parsed.hostname in ('localhost', '127.0.0.1', 'testserver'):
            return True
        configured = self.config.get('trusted_origins', [])
        origin = parsed.scheme.replace('wss', 'https').replace('ws', 'http')+'://'+parsed.netloc
        return origin in configured and parsed.scheme in ('https', 'wss')


PAIR_PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Pair Homebrain</title>
<style>body{font:20px system-ui;max-width:32rem;margin:10vh auto;padding:1rem;background:#101820;color:#fff}
input,button{font:inherit;padding:.8rem;width:100%;box-sizing:border-box;margin:.5rem 0}</style>
<h1>Pair this device</h1><p>On your connected Mac, open Homebrain Settings and press Pair device.
Enter the one-time code shown there. It expires after three minutes.</p>
<form method="post" action="/pair">RETURN_FIELD<label>Pairing code<input name="code" inputmode="numeric"
pattern="[0-9]{8}" maxlength="8" autocomplete="one-time-code" required></label>
<button type="submit">Pair and open Homebrain</button></form>
<p>Opening Homebrain does not enable robot control.</p></html>'''


def install(app, auth):
    @app.post('/api/lab/v1/auth/pairing')
    def pairing():
        return auth.issue_pairing()

    @app.get('/pair')
    def page(request: Request, return_to: str = '/lab'):
        destination = return_path(return_to)
        if auth.authorized('', request.cookies.get('homebrain', '')):
            return RedirectResponse(destination, status_code=303)
        field = '<input type="hidden" name="return_to" value="' + html.escape(destination, quote=True) + '">'
        return HTMLResponse(PAIR_PAGE.replace('RETURN_FIELD', field))

    @app.post('/pair')
    async def pair(request: Request):
        if request.url.scheme != 'https':
            raise HTTPException(403, 'Pairing requires the trusted HTTPS entry.')
        form = await request.form()
        auth.consume_pairing(str(form.get('code', '')), request.client.host if request.client else 'unknown')
        return auth.session(RedirectResponse(return_path(form.get('return_to', '/lab')), status_code=303), secure=True)
