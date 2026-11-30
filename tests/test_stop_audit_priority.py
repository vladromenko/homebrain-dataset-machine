"""Software-only native STOP facade checks; no hardware stop or motion is exercised."""
import asyncio
import sqlite3
import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.lab.service import Lab


def hold_writer(path, locked, release):
    with sqlite3.connect(path) as db:
        db.execute('BEGIN IMMEDIATE');locked.set();release.wait(2)


async def drain(lab):
    while lab.workers:await asyncio.gather(*tuple(lab.workers))


def test_existing_native_stop_never_waits_for_a_common_journal_writer(tmp_path):
    lab=Lab({'runtime':str(tmp_path)});native={'requested':True,'fixture':'no hardware'}
    lab.native=SimpleNamespace(stop=AsyncMock(return_value=native))
    locked=threading.Event();release=threading.Event()
    writer=threading.Thread(target=hold_writer,args=(lab.journal.path,locked,release));writer.start()
    async def exercise():
        assert await asyncio.to_thread(locked.wait,1)
        started=time.monotonic()
        try:
            assert await lab.emergency_stop('so101')==native
            assert time.monotonic()-started<.3
            assert not release.is_set()
        finally:release.set()
        await drain(lab)
    try:asyncio.run(exercise())
    finally:release.set();writer.join(timeout=3)
    lab.native.stop.assert_awaited_once_with('so101')


def test_page_cancellation_does_not_cancel_an_already_requested_native_stop(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    async def exercise():
        called=asyncio.Event();finish=asyncio.Event();completed=[]
        async def native_stop(robot):
            called.set();await finish.wait();completed.append(robot);return {'requested':True,'fixture':'no hardware'}
        lab.native=SimpleNamespace(stop=native_stop)
        caller=asyncio.create_task(lab.emergency_stop('so101'));await called.wait();caller.cancel()
        with pytest.raises(asyncio.CancelledError):await caller
        finish.set();await drain(lab);assert completed==['so101']
    asyncio.run(exercise())


def test_audit_failure_cannot_replace_the_authoritative_native_stop_result(tmp_path,caplog):
    lab=Lab({'runtime':str(tmp_path)});native={'requested':True,'fixture':'no hardware'}
    lab.native=SimpleNamespace(stop=AsyncMock(return_value=native))
    lab.journal.event=Mock(side_effect=sqlite3.OperationalError('fixture write unavailable'))
    async def exercise():
        assert await lab.emergency_stop('so101')==native
        await drain(lab)
    asyncio.run(exercise());lab.native.stop.assert_awaited_once_with('so101')
    assert 'STOP audit' in caplog.text
