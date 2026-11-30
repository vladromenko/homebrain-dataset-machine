"""A real SQLite writer wait must not starve unrelated control-server requests."""
import asyncio
import sqlite3
import threading
import time
from types import SimpleNamespace
import httpx
from fastapi import FastAPI
from homebrain.lab.journal import Journal
from homebrain.lab.observations import install


def hold_writer(path, locked, release):
    with sqlite3.connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("INSERT INTO events VALUES(NULL,NULL,'test_lock',0,0,'{}')")
        locked.set()
        release.wait(2)


def test_sqlite_intent_wait_yields_and_still_precedes_native_effect(tmp_path):
    journal=Journal(tmp_path/'lab.sqlite');locked=threading.Event();release=threading.Event();calls=[]
    writer=threading.Thread(target=hold_writer,args=(journal.path,locked,release));writer.start()
    async def native(*args):
        assert journal.events()[-1]['kind']=='simulation_intent'
        calls.append(args)
        return {'owner':'test','paused':True}
    app=FastAPI();install(app,SimpleNamespace(journal=journal,native=SimpleNamespace(request=native)))
    @app.get('/health')
    async def health():return {'ready':True}
    async def exercise():
        assert await asyncio.to_thread(locked.wait,1)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test') as client:
            started=time.monotonic()
            pending=asyncio.create_task(client.post('/api/lab/v1/simulation/shared',json={'command':'heartbeat','arguments':{'operator':'test'}}))
            try:
                await asyncio.sleep(.03)
                response=await asyncio.wait_for(client.get('/health'),.2)
                assert response.status_code==200 and time.monotonic()-started<.3
                assert not calls and not pending.done()
            finally:release.set()
            assert (await pending).status_code==200
    try:asyncio.run(exercise())
    finally:release.set();writer.join(timeout=3)
    assert len(calls)==2
