"""Connection-local native permits; all callbacks and transports are inert."""
import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock

from fastapi import WebSocketDisconnect
import pytest

from homebrain.lab.service import Lab
from homebrain.native_adapters.control import Controls

SESSION = {'session_id':'same-technical-task','robot_id':'so101'}
DATASET = 'ds_'+'a'*16


@pytest.fixture(autouse=True)
def block_external_effects(monkeypatch):
    import socket
    try:
        import serial
    except ImportError:
        serial = None
    def denied(*args,**kwargs):
        raise AssertionError('Physical serial and outbound sockets are forbidden')
    if serial is not None:
        monkeypatch.setattr(serial,'Serial',denied)
    monkeypatch.setattr(socket.socket,'connect',denied)


class Native:
    def __init__(self):
        self.active = None
        self.pause = False
        self.lookup_started = asyncio.Event()
        self.gate = asyncio.Event()
        self.stops = []
        self.finalizing = set()
        self.independent = []

    async def request(self,service,endpoint,body=None):
        assert service == 'studio'
        if endpoint == '/api/lab/lease':
            if self.pause:
                self.pause = False
                self.lookup_started.set()
                await self.gate.wait()
            return {'active':{'operation_id':self.active} if self.active else None}
        assert endpoint == '/api/lab/lease/stop'
        operation = body['operation_id']
        if operation in self.finalizing:
            return {'requested':False,'reason':'Fixture native writer is finalizing'}
        assert operation == self.active
        self.stops.append(operation)
        self.active = None
        return {'requested':True,'fixture_only':True}

    async def stop(self,robot):
        self.independent.append(robot)
        return {'requested':True,'fixture_only':True}


class Socket:
    def __init__(self,*,hold_accept=False):
        self.accept_started = asyncio.Event()
        self.accept_gate = asyncio.Event()
        if not hold_accept:
            self.accept_gate.set()
        self.entered = asyncio.Event()
        self.disconnect = asyncio.Event()
        self.closed = []

    async def accept(self):
        self.accept_started.set()
        await self.accept_gate.wait()

    async def close(self,**kwargs):
        self.closed.append(kwargs)


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('HOMEBRAIN_LAB_HANDOVER_DIR',str(tmp_path/'handover'))
    lab = object.__new__(Lab)
    lab.native = Native()
    lab.journal = SimpleNamespace(event=Mock())
    lab.controls = Controls(lab)
    async def held_connection(socket,session,entry):
        socket.entered.set()
        await socket.disconnect.wait()
        raise WebSocketDisconnect()
    monkeypatch.setattr(lab.controls,'so101',held_connection)
    return lab,lab.controls,lab.native


async def open_connection(controls,socket):
    task = asyncio.create_task(controls.open(socket,SESSION))
    await asyncio.wait_for(socket.entered.wait(),1)
    entry = controls.connections[SESSION['session_id']]
    entry.update(last_packet=time.monotonic(),owned=True)
    operation = controls.permit(SESSION,7)
    entry['operation_id'] = operation
    return task,entry,operation


async def close_connections(tasks,sockets,native):
    native.gate.set()
    for socket in sockets:
        socket.accept_gate.set()
        socket.disconnect.set()
    await asyncio.wait_for(asyncio.gather(*tasks,return_exceptions=True),1)


async def reconnect_during_cleanup(controls,native):
    old_socket,new_socket = Socket(),Socket()
    old_task,old_entry,controller = await open_connection(controls,old_socket)
    tasks = [old_task]
    writer = controls.permit(SESSION,7,DATASET)
    old_entry['operation_id'],native.active = writer,writer
    native.pause = True
    try:
        old_socket.disconnect.set()
        await asyncio.wait_for(native.lookup_started.wait(),1)
        new_task,new_entry,new_operation = await open_connection(controls,new_socket)
        tasks.append(new_task)
        native.active = new_operation
        native.gate.set()
        await asyncio.wait_for(old_task,1)
        assert native.stops == [], 'Old cleanup must not STOP a new connection operation'
        assert controls.connections[SESSION['session_id']] is new_entry
        assert new_entry['owned'] and not controls.leases.entries[new_operation]['revoked']
        assert controls.leases.entries[controller]['revoked']
        assert controls.leases.entries[writer]['revoked']
    finally:
        await close_connections(tasks,[old_socket,new_socket],native)


def test_old_disconnect_lookup_cannot_stop_a_reconnected_same_session(setup):
    _,controls,native = setup
    asyncio.run(reconnect_during_cleanup(controls,native))


async def concurrent_accepts(controls,native):
    old_socket,new_socket = Socket(hold_accept=True),Socket()
    old_task = asyncio.create_task(controls.open(old_socket,SESSION))
    tasks = [old_task]
    try:
        await asyncio.wait_for(old_socket.accept_started.wait(),1)
        new_task = asyncio.create_task(controls.open(new_socket,SESSION))
        tasks.append(new_task)
        await asyncio.sleep(0)
        assert new_socket.closed and new_socket.closed[0]['code'] == 4409
        assert not new_socket.entered.is_set()
    finally:
        await close_connections(tasks,[old_socket,new_socket],native)


def test_first_connection_reserves_robot_before_awaiting_accept(setup):
    _,controls,native = setup
    asyncio.run(concurrent_accepts(controls,native))


def new_entry(controls):
    entry = {'last_packet':time.monotonic(),'owned':True,'native':None,'robot_id':'so101'}
    controls.connections[SESSION['session_id']] = entry
    operation = controls.permit(SESSION,7)
    entry['operation_id'] = operation
    return entry,operation


def test_revoke_is_scoped_and_retains_the_new_dataset_alias(setup):
    _,controls,_ = setup
    old_entry,controller = new_entry(controls)
    writer = controls.permit(SESSION,7,DATASET)
    _,replacement = new_entry(controls)
    replacement_writer = controls.permit(SESSION,7,DATASET)
    unrelated = controls.leases.issue('another-session',7)
    controls.leases.revoke(SESSION['session_id'],old_entry['owned_operations']|{unrelated})
    assert controls.leases.entries[controller]['revoked'] and controls.leases.entries[writer]['revoked']
    assert not any(controls.leases.entries[op]['revoked'] for op in [replacement,replacement_writer,unrelated])
    alias = json.loads((controls.leases.folder/('dataset-'+DATASET+'.json')).read_text())
    assert alias['operation_id'] == replacement_writer and not alias['revoked']


async def controller_to_writer_release(controls,native,finalizing=False):
    from homebrain.native_adapters.so101_input import bind
    entry,controller = new_entry(controls)
    bind(entry,'manual',controller,7)
    native.active = controller
    session = {**SESSION,'project_state':{'input_mode':'manual'}}
    status = {'hardware_stop_generation':7,'recording':{'active':False},'teleoperation':{'active':True}}
    writer = await controls.record_permit(session,status,DATASET,{'expected_native_generation':7})
    assert entry['owned_operations'] == {controller,writer} and entry['operation_id'] == writer
    native.active = writer
    if finalizing:
        controls.leases.finalize(SESSION['session_id'])
        native.finalizing.add(writer)
    await controls.release(session,entry)
    assert not entry['owned']
    assert all(controls.leases.entries[op]['revoked'] for op in [controller,writer])
    assert native.stops == ([] if finalizing else [writer])
    assert native.active == (writer if finalizing else None)
    if finalizing:
        assert controls.leases.entries[writer]['state'] == 'finalizing'


@pytest.mark.parametrize('finalizing',[False,True])
def test_current_connection_releases_its_writer_and_preserves_native_finalization(setup,finalizing):
    _,controls,native = setup
    asyncio.run(controller_to_writer_release(controls,native,finalizing))


async def replace_during_direct_stop(lab,controls,native,*,release):
    entry,old_operation = new_entry(controls)
    native.active,native.pause = old_operation,True
    pending = asyncio.create_task(controls.release(SESSION,entry) if release else lab.stop_owned(SESSION))
    try:
        await asyncio.wait_for(native.lookup_started.wait(),1)
        entry['last_packet'] = time.monotonic()
        replacement = controls.permit(SESSION,7)
        entry['operation_id'],native.active = replacement,replacement
        native.gate.set()
        await asyncio.wait_for(pending,1)
        assert not native.stops and not controls.leases.entries[replacement]['revoked']
        assert entry['owned'], 'Old cleanup must not clear a later explicit permit on the same entry'
    finally:
        native.gate.set()
        await asyncio.wait_for(pending,1)


@pytest.mark.parametrize('release',[False,True])
def test_pending_lookup_freezes_scope_before_same_connection_reenable(setup,release):
    lab,controls,native = setup
    asyncio.run(replace_during_direct_stop(lab,controls,native,release=release))


async def old_finally_keeps_replacement(controls,native):
    socket = Socket()
    old_task,old_entry,old_operation = await open_connection(controls,socket)
    try:
        replacement,operation = new_entry(controls)
        native.active = operation
        socket.disconnect.set()
        await asyncio.wait_for(old_task,1)
        assert controls.connections[SESSION['session_id']] is replacement
        assert replacement['owned'] and not controls.leases.entries[operation]['revoked']
        assert controls.leases.entries[old_operation]['revoked'] and not native.stops
    finally:
        await close_connections([old_task],[socket],native)


def test_old_open_finally_does_not_remove_an_already_replaced_entry(setup):
    _,controls,native = setup
    asyncio.run(old_finally_keeps_replacement(controls,native))


def test_unissued_connection_cannot_stop_but_independent_stop_remains_available(setup):
    lab,_,native = setup
    async def exercise():
        native.pause = True
        result = await asyncio.wait_for(lab.stop_owned(SESSION),.5)
        assert result['requested'] is False and not native.lookup_started.is_set()
        assert (await lab.emergency_stop('so101'))['requested'] is True
        assert native.independent == ['so101'] and not native.stops
    asyncio.run(exercise())


def test_explicit_handoff_releases_only_the_current_connection_permits(setup):
    _,controls,native = setup
    async def exercise():
        entry,operation = new_entry(controls)
        native.active = operation
        socket = SimpleNamespace(receive_json=AsyncMock(return_value={'kind':'handoff'}),
            send_json=AsyncMock(),close=AsyncMock())
        await controls.browser(socket,SESSION,entry)
        socket.send_json.assert_awaited_once_with({'kind':'control_released','requires_explicit_reconnect':True})
        assert socket.close.call_args.kwargs['code'] == 4400
        assert native.stops == [operation] and controls.leases.entries[operation]['revoked']
        assert not entry['owned']
    asyncio.run(exercise())
