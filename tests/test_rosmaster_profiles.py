"""Native arm/base channel separation; inert transport and no hardware imports."""
import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from homebrain.native_adapters.control import Controls
from homebrain.native_adapters.rosmaster_input import channels, mask
from evaluation.motion_policy_fixture import policy

INPUT = dict(kind='input', drive=[1, -1, .5], arm=[.3, -.2, 1], pitch=.4, roll=-.5, grip=1, slow=True)


@pytest.fixture(autouse=True)
def block_connections(monkeypatch):
    import socket
    def denied(*args, **kwargs):
        raise AssertionError('Inert ROSMASTER profile tests cannot open network connections')
    monkeypatch.setattr(socket.socket, 'connect', denied)


@pytest.mark.parametrize('profiles,base,arm', [
    (['rosmaster_manual'], True, True), (['rosmaster_dock'], True, False),
    (['rosmaster_pick_place'], False, True), (['rosmaster_dock_rgbd_lidar'], True, False),
    (['rosmaster_manual', 'rosmaster_pick_place'], False, True),
    (['rosmaster_dock', 'rosmaster_pick_place'], False, False),
    (['rosmaster_pick_place', 'rosmaster_dock'], False, False),
    (['unknown', 'rosmaster_manual'], False, False), ([], False, False),
])
def test_selected_and_actual_native_profiles_intersect(profiles, base, arm):
    assert channels(profiles) == {'base': base, 'arm': arm}


@pytest.mark.parametrize('selected,actual,base,arm', [
    ('rosmaster_manual', 'rosmaster_manual', True, True),
    ('rosmaster_pick_place', 'rosmaster_manual', False, True),
    ('rosmaster_manual', 'rosmaster_dock', True, False),
    ('rosmaster_pick_place', 'rosmaster_dock', False, False),
])
def test_mask_keeps_allowed_values_and_removes_forbidden_channels(selected, actual, base, arm):
    before = dict(INPUT)
    result = mask(INPUT, {'rosmaster_profile': selected, 'state': {'session_profile': actual}})
    assert result['drive'] == (INPUT['drive'] if base else [0, 0, 0])
    assert result['arm'] == (INPUT['arm'] if arm else [0, 0, 0])
    assert all(result[key] == (INPUT[key] if arm else 0) for key in ('pitch', 'roll', 'grip'))
    assert result['slow'] is True and 'kind' not in result
    assert INPUT == before


def test_transport_masks_actual_native_profile_without_changing_stop():
    transport = SimpleNamespace(send=AsyncMock())
    controls = Controls(SimpleNamespace(native=SimpleNamespace(request=AsyncMock(return_value=policy()))))
    entry = {'native': transport, 'rosmaster_profile': 'rosmaster_manual', 'state': {'session_profile': 'rosmaster_dock'}}
    asyncio.run(controls.input({'robot_id': 'rosmaster'}, entry, INPUT))
    packet = json.loads(transport.send.await_args.args[0])
    assert packet['drive'] == INPUT['drive'] and packet['arm'] == [0, 0, 0]
    asyncio.run(controls.input({'robot_id': 'rosmaster'}, entry, {'kind': 'clear_inputs'}))
    assert json.loads(transport.send.await_args.args[0]) == dict(drive=[0, 0, 0], arm=[0, 0, 0], pitch=0, roll=0, grip=0, slow=True)


def test_enable_target_masks_before_native_ack_and_old_readback():
    session = {'session_id': 'fixture', 'robot_id': 'rosmaster'}
    entry = {'last_packet': time.monotonic(), 'native': SimpleNamespace(), 'state': {'session_profile': 'rosmaster_dock'}}
    lab = SimpleNamespace(journal=SimpleNamespace(profile=Mock()))
    lab.native = SimpleNamespace(request=AsyncMock(side_effect=[policy(),{'generation': 3}, {'status': 'accepted'}]))
    controls = Controls(lab); controls.connections['fixture'] = entry
    packets = []
    async def sent(raw):
        packets.append(json.loads(raw))
        assert entry['rosmaster_profile'] == 'rosmaster_pick_place'
        assert mask(INPUT, entry) == dict(drive=[0, 0, 0], arm=[0, 0, 0], pitch=0, roll=0, grip=0, slow=True)
    entry['native'].send = sent
    asyncio.run(controls.command(session, {'action': 'enable', 'profile': 'rosmaster_pick_place', 'expected_generation': 3}))
    assert entry['owned'] is True
    assert packets[0] == dict(drive=[0, 0, 0], arm=[0, 0, 0], pitch=0, roll=0, grip=0, slow=True)
    assert packets[1]['action'] == 'enable'
