"""Slow passive status cannot delay the existing leased manual neutral path."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi import WebSocketDisconnect

from homebrain.native_adapters.control import Controls


SESSION = {'session_id':'technical-session','robot_id':'so101'}


class Socket:
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.leases = asyncio.Queue()
        self.statuses = asyncio.Queue()
        self.rearms = asyncio.Queue()
        self.reader_cancelled = asyncio.Event()
        self.reader_task = None
        self.accept = AsyncMock()
        self.close = AsyncMock()

    async def receive_json(self):
        self.reader_task = asyncio.current_task()
        try:
            value = await self.incoming.get()
        except asyncio.CancelledError:
            self.reader_cancelled.set()
            raise
        if isinstance(value, Exception):
            raise value
        return value

    async def send_json(self, value):
        if value['kind']=='browser_lease':
            await self.leases.put(value)
        if value['kind']=='manual_rearm_required':
            await self.rearms.put(value)
        if value['kind']=='native_status':
            await self.statuses.put(value)


class Native:
    def __init__(self):
        self.status_started = asyncio.Event()
        self.status_gate = asyncio.Event()
        self.status_cancelled = asyncio.Event()
        self.neutral = asyncio.Event()
        self.packets = []
        self.status_calls = 0
        self.error = None
        self.status_task = None

    async def request(self, service, endpoint, body=None):
        assert service == 'studio'
        if endpoint=='/api/lab/status':
            self.status_calls += 1
            self.status_task = asyncio.current_task()
            self.status_started.set()
            try:
                await self.status_gate.wait()
            except asyncio.CancelledError:
                self.status_cancelled.set()
                raise
            if self.error:
                raise self.error
            return {'teleoperation':{'active':True},'recording':{'active':False}}
        if endpoint=='/api/lab/manual/capabilities':
            return {'joints':[{'name':'wrist_roll'}],'hardware_opened':False}
        assert endpoint == '/api/lab/manual/input'
        self.packets.append(body)
        if not body['velocities']:
            self.neutral.set()
        return {'accepted':True}


def setup_controls(tmp_path, monkeypatch):
    monkeypatch.setenv('HOMEBRAIN_LAB_HANDOVER_DIR', str(tmp_path/'handover'))
    native = Native()
    lab = SimpleNamespace(native=native, stop_owned=AsyncMock(), journal=SimpleNamespace(event=Mock()))
    controls = Controls(lab)
    controls.leases = SimpleNamespace(heartbeat=Mock(), revoke=Mock())
    return controls, lab, native


async def start(controls, native):
    socket = Socket()
    task = asyncio.create_task(controls.open(socket, SESSION))
    await asyncio.wait_for(native.status_started.wait(), .5)
    entry = controls.connections[SESSION['session_id']]
    entry.update(owned=True, input_mode='manual', operation_id='owned-native-operation', native_generation=5,
                 owned_operations={'owned-native-operation'})
    return socket, task


def test_passive_status_block_does_not_delay_heartbeat_manual_or_neutral(tmp_path, monkeypatch):
    controls, lab, native = setup_controls(tmp_path, monkeypatch)
    async def exercise():
        socket, task = await start(controls, native)
        try:
            await socket.incoming.put({'kind':'heartbeat'})
            proof = await asyncio.wait_for(socket.leases.get(), .2)
            packet = {'kind':'manual_input','expected_input_epoch':proof['input_epoch'],
                      'input_window':proof['input_window'],'expected_native_generation':5,'precision':True}
            await socket.incoming.put({**packet,'sequence':0,'velocities':{'wrist_roll':1.}})
            await socket.incoming.put({**packet,'sequence':1,'velocities':{}})
            await asyncio.wait_for(native.neutral.wait(), .2)
            assert native.status_gate.is_set() is False
            assert [row['velocities'] for row in native.packets] == [{'wrist_roll':1.},{}]
            assert native.status_calls == 1
            controls.leases.heartbeat.assert_called_once_with(SESSION['session_id'])
        finally:
            await socket.incoming.put(WebSocketDisconnect())
            await asyncio.wait_for(task, .5)
        assert native.status_cancelled.is_set() and native.status_task.done()
        assert socket.reader_task.done() and not controls.connections
        controls.leases.revoke.assert_called_once_with(SESSION['session_id'],frozenset({'owned-native-operation'}))
        lab.stop_owned.assert_awaited_once_with(SESSION,frozenset({'owned-native-operation'}))
    asyncio.run(exercise())


def test_passive_failure_cancels_reader_and_releases_once_without_enable(tmp_path, monkeypatch):
    controls, lab, native = setup_controls(tmp_path, monkeypatch)
    async def exercise():
        socket, task = await start(controls, native)
        native.error = OSError('Passive native status unavailable')
        native.status_gate.set()
        await asyncio.wait_for(task, .5)
        assert socket.reader_cancelled.is_set() and socket.reader_task.done()
        assert native.status_task.done() and not controls.connections
        assert not native.packets
        controls.leases.heartbeat.assert_not_called()
        controls.leases.revoke.assert_called_once_with(SESSION['session_id'],frozenset({'owned-native-operation'}))
        lab.stop_owned.assert_awaited_once_with(SESSION,frozenset({'owned-native-operation'}))
        released = lab.journal.event.call_args.args
        assert released[:2] == (SESSION['session_id'],'control_release')
        assert released[3]['reason'] == 'OSError: Passive native status unavailable'
        assert released[3]['operation_id'] == 'owned-native-operation'
    asyncio.run(exercise())


def test_normal_passive_status_still_forwards_native_manual_capabilities(tmp_path, monkeypatch):
    controls, lab, native = setup_controls(tmp_path, monkeypatch)
    async def exercise():
        socket, task = await start(controls, native)
        try:
            native.status_gate.set()
            message = await asyncio.wait_for(socket.statuses.get(), .2)
            assert message['data']['teleoperation'] == {'active':True}
            assert message['data']['manual']['joints'] == [{'name':'wrist_roll'}]
            assert message['data']['manual']['hardware_opened'] is False
            controls.leases.heartbeat.assert_not_called()
        finally:
            await socket.incoming.put(WebSocketDisconnect())
            await asyncio.wait_for(task, .5)
        assert native.status_task.done() and socket.reader_task.done()
        lab.stop_owned.assert_awaited_once_with(SESSION,frozenset({'owned-native-operation'}))
        assert not controls.connections
    asyncio.run(exercise())


def test_rearm_ack_is_forwarded_without_autonomous_neutral_or_heartbeat(tmp_path,monkeypatch):
    controls,lab,native=setup_controls(tmp_path,monkeypatch)
    from homebrain.native_adapters import so101_input
    result={'accepted':False,'requires_neutral':True}
    proxy=AsyncMock(return_value=result)
    monkeypatch.setattr(so101_input,'input_packet',proxy)
    async def exercise():
        socket,task=await start(controls,native)
        try:
            await socket.incoming.put({'kind':'heartbeat'})
            proof=await asyncio.wait_for(socket.leases.get(),.2)
            await socket.incoming.put({'kind':'manual_input','velocities':{'wrist_roll':1.}})
            message=await asyncio.wait_for(socket.rearms.get(),.2)
            assert message=={'kind':'manual_rearm_required','input_epoch':proof['input_epoch']}
            assert controls.connections[SESSION['session_id']]['owned']
            assert not native.packets
            controls.leases.heartbeat.assert_called_once_with(SESSION['session_id'])
        finally:
            await socket.incoming.put(WebSocketDisconnect())
            await asyncio.wait_for(task,.5)
    asyncio.run(exercise())


def test_old_rearm_ack_cannot_clear_the_replacement_operation(tmp_path,monkeypatch):
    controls,lab,native=setup_controls(tmp_path,monkeypatch)
    from homebrain.native_adapters import so101_input
    socket=Socket();entry={'operation_id':'old','input_epoch':'same'}
    async def replaced(*args):
        entry['operation_id']='new'
        return {'accepted':False,'requires_neutral':True}
    monkeypatch.setattr(so101_input,'input_packet',replaced)
    asyncio.run(controls.manual(socket,SESSION,entry,{}))
    assert socket.rearms.empty() and not native.packets
