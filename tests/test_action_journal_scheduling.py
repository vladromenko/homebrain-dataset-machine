"""Native action intent must remain durable without blocking the control event loop."""
import asyncio
import sqlite3
import threading
import time
from homebrain.lab.contracts import ActionRequest
from homebrain.lab.service import Lab


def hold_writer(path, locked, release):
    with sqlite3.connect(path) as db:
        db.execute('BEGIN IMMEDIATE');locked.set();release.wait(2)


def test_action_intent_wait_yields_and_commits_before_any_native_dispatch(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    lab.journal.save_session({'session_id':'fixture','task_id':'station-setup','project_id':'smart-swarm','revision':1})
    locked=threading.Event();release=threading.Event();observed=[]
    writer=threading.Thread(target=hold_writer,args=(lab.journal.path,locked,release));writer.start()
    async def effect(operation,request):
        assert any(row['id']==operation for row in lab.journal.unresolved())
        observed.append(operation);return {'status':'accepted'}
    lab.project_action=effect
    request=ActionRequest(action='capture_station',project_id='smart-swarm',session_id='fixture',
        target_id='station-setup',expected_revision=1,idempotency_key='sqlite-intent-fixture')
    async def exercise():
        assert await asyncio.to_thread(locked.wait,1)
        started=time.monotonic();pending=asyncio.create_task(lab.action(request))
        try:
            await asyncio.sleep(.03)
            assert time.monotonic()-started<.3
            assert not observed and not pending.done()
        finally:release.set()
        assert (await pending)['status']=='accepted'
    try:asyncio.run(exercise())
    finally:release.set();writer.join(timeout=3)
    assert len(observed)==1
