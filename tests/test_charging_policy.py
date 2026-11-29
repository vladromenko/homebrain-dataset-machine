"""Charging restriction blocks physical admission/transport, not passive data."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.config import load
from homebrain.lab import manual,transitions
from homebrain.lab.motion_policy import reason,snapshot
from homebrain.native_adapters.control import Controls

CONFIG={'motion_inhibited_robots':['rosmaster','tank']}


def test_production_configuration_defaults_mobile_motion_to_inhibited(tmp_path,monkeypatch):
    file=tmp_path/'config.json';file.write_text(json.dumps({'runtime':str(tmp_path/'runtime')}))
    monkeypatch.setenv('HOMEBRAIN_CONFIG',str(file))
    config=load()
    assert all(snapshot(config)['robots'][robot]['motion_allowed'] is False for robot in ('tank','rosmaster'))
    assert reason(config,'so101') is None


@pytest.mark.parametrize('invalid',[None,True,'released',[123],['unknown']])
def test_invalid_local_restriction_fails_closed(invalid):
    assert reason({'motion_inhibited_robots':invalid},'tank')
    assert reason({'motion_inhibited_robots':invalid},'rosmaster')


@pytest.mark.parametrize('robot',['tank','rosmaster'])
@pytest.mark.parametrize('handler',[manual.enable,manual.prepare_recording,transitions.prepare,transitions.enable,transitions.start])
def test_actuator_acquiring_start_rejects_before_native_access(robot,handler):
    lab=SimpleNamespace(config=CONFIG,native=SimpleNamespace(request=AsyncMock()),controls=SimpleNamespace(require=Mock()))
    with pytest.raises(PermissionError,match='charging'):
        asyncio.run(handler(lab,{'robot_id':robot},{}))
    lab.native.request.assert_not_awaited();lab.controls.require.assert_not_called()


@pytest.mark.parametrize('robot',['tank','rosmaster'])
@pytest.mark.parametrize('kind',['key','input','native_action','clear_inputs','heartbeat'])
def test_charging_packets_are_never_forwarded_or_queued(robot,kind):
    controls=Controls.__new__(Controls);controls.lab=SimpleNamespace(config=CONFIG)
    native=SimpleNamespace(send=AsyncMock())
    packet={'kind':kind,'code':'KeyW','pressed':True,'drive':[1,0,0],'arm':[1,1,1],'action':'preset','name':'carry'}
    entry={'native':native}
    asyncio.run(controls.input({'robot_id':robot},entry,packet))
    native.send.assert_not_awaited();assert entry=={'native':native}


@pytest.mark.parametrize('robot',['tank','rosmaster'])
def test_charging_view_uses_passive_read_without_native_control_socket(robot,monkeypatch):
    import homebrain.native_adapters.control as module
    monkeypatch.setattr(module,'connect',Mock(side_effect=AssertionError('Physical native WS opened')))
    controls=Controls.__new__(Controls);controls.lab=SimpleNamespace(config=CONFIG)
    controls.stationary=AsyncMock()
    socket=object();session={'robot_id':robot};entry={'native':None,'owned':False}
    asyncio.run(controls.mobile(socket,session,entry))
    controls.stationary.assert_awaited_once_with(socket,session,entry)
    module.connect.assert_not_called()


@pytest.mark.parametrize('action',['enable','record_start','preset','leader','mirror_on'])
def test_direct_native_commands_cannot_bypass_restricted_admission(action):
    controls=Controls.__new__(Controls);controls.lab=SimpleNamespace(config=CONFIG);controls.require=Mock()
    with pytest.raises(PermissionError,match='charging'):
        asyncio.run(controls.command({'robot_id':'rosmaster'},{'action':action}))
    controls.require.assert_not_called()


@pytest.mark.parametrize('robot,path',[('tank','/api/fleet/live'),('rosmaster','/api/lab/rosmaster/status')])
def test_stationary_browser_link_only_reads_the_correct_robot(robot,path):
    controls=Controls.__new__(Controls)
    controls.lab=SimpleNamespace(config=CONFIG,native=SimpleNamespace(request=AsyncMock(return_value={'robots':{'tank':{'source':'native'}}})))
    controls.browser=AsyncMock();socket=SimpleNamespace(send_json=AsyncMock())
    session={'robot_id':robot};entry={'native':None,'owned':False}
    asyncio.run(controls.stationary(socket,session,entry))
    controls.lab.native.request.assert_awaited_once_with('explorer',path)
    assert socket.send_json.await_args.args[0]['owner'] is None
    assert entry=={'native':None,'owned':False}
