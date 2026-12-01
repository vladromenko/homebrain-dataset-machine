"""Read-through native authority; inert transports, no physical operations."""
import asyncio
import copy
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.config import load
from homebrain.lab import manual,transitions
from homebrain.lab.motion_policy import reason,snapshot,CONTRACT
from homebrain.lab.service import Lab
from homebrain.native_adapters.control import Controls


def policy(state='charging'):
    return {'contract_version':CONTRACT,'robots':{robot:{'state':state,'motion_allowed':state=='released',
        'reason':'Charging: native physical motion inhibited' if state=='charging' else 'Explicit native enable permitted',
        'source':'native_fixture','stationary_capture_allowed':True,'requires_explicit_enable':True}
        for robot in ('tank','rosmaster')}}


def lab_with(data=None,stale=None):
    return SimpleNamespace(config={'motion_inhibited_robots':stale or []},
        native=SimpleNamespace(request=AsyncMock(return_value=policy() if data is None else data)),
        controls=SimpleNamespace(require=Mock()))


def test_configuration_has_no_competing_mobile_authority(tmp_path,monkeypatch):
    file=tmp_path/'config.json';file.write_text(json.dumps({'runtime':str(tmp_path/'runtime')}))
    monkeypatch.setenv('HOMEBRAIN_CONFIG',str(file))
    assert 'motion_inhibited_robots' not in load()
    lab=lab_with();assert asyncio.run(reason(lab,'so101')) is None
    lab.native.request.assert_not_awaited()


@pytest.mark.parametrize('bad',[True,'released',{}, {'contract_version':'unknown'},
    {'contract_version':CONTRACT,'robots':{'tank':{'state':'charging','motion_allowed':True}}},
    {'contract_version':CONTRACT,'robots':{'tank':{'state':'charging','motion_allowed':False,'reason':None}}}])
def test_invalid_native_policy_closes_mobile_motion_only(bad):
    lab=lab_with(bad)
    observed=asyncio.run(snapshot(lab))
    assert all(not row['motion_allowed'] for row in observed['robots'].values())
    assert all(row['stationary_capture_allowed'] for row in observed['robots'].values())
    assert asyncio.run(reason(lab,'so101')) is None


def test_native_changes_override_stale_common_flags_without_restart_or_config_edits():
    data=policy();lab=lab_with(stale=['tank','rosmaster']);original=copy.deepcopy(lab.config)
    lab.native.request=AsyncMock(side_effect=lambda *args:copy.deepcopy(data))
    assert asyncio.run(reason(lab,'rosmaster'))
    data['robots']['rosmaster']=policy('released')['robots']['rosmaster']
    assert asyncio.run(reason(lab,'rosmaster')) is None
    assert asyncio.run(snapshot(lab))['robots']['rosmaster']['reason']=='Explicit native enable permitted'
    data['robots']['rosmaster']=policy()['robots']['rosmaster'];lab.config['motion_inhibited_robots']=[]
    assert asyncio.run(reason(lab,'rosmaster'))
    lab.config['motion_inhibited_robots']=original['motion_inhibited_robots'];assert lab.config==original
    assert all(call.args==('explorer','/api/lab/motion-policy') for call in lab.native.request.await_args_list)


def test_native_policy_unavailability_never_blocks_so101_or_uses_stale_release():
    lab=lab_with();lab.native.request.side_effect=OSError('Native policy unavailable')
    assert asyncio.run(reason(lab,'tank')) and asyncio.run(reason(lab,'rosmaster'))
    lab.native.request.reset_mock();assert asyncio.run(reason(lab,'so101')) is None
    lab.native.request.assert_not_awaited()


def test_invalid_or_off_tank_policy_does_not_block_an_independent_robot():
    data=policy('released');data['robots']['tank']={}
    lab=lab_with(data)
    assert asyncio.run(reason(lab,'tank'))
    assert asyncio.run(reason(lab,'rosmaster')) is None
    lab.native.request.reset_mock();assert asyncio.run(reason(lab,'so101')) is None
    lab.native.request.assert_not_awaited()


@pytest.mark.parametrize('robot',['tank','rosmaster'])
@pytest.mark.parametrize('handler',[manual.enable,manual.prepare_recording,transitions.prepare,transitions.enable,transitions.start])
def test_actuator_start_reads_native_policy_then_rejects_before_other_access(robot,handler):
    lab=lab_with()
    with pytest.raises(PermissionError,match='Charging'):
        asyncio.run(handler(lab,{'robot_id':robot},{}))
    lab.native.request.assert_awaited_once_with('explorer','/api/lab/motion-policy')
    lab.controls.require.assert_not_called()


@pytest.mark.parametrize('robot',['tank','rosmaster'])
@pytest.mark.parametrize('kind',['key','input','native_action','clear_inputs','heartbeat'])
def test_charging_packets_are_never_forwarded_or_queued(robot,kind):
    controls=Controls.__new__(Controls);controls.lab=lab_with();native=SimpleNamespace(send=AsyncMock())
    packet={'kind':kind,'code':'KeyW','pressed':True,'drive':[1,0,0],'arm':[1,1,1],'action':'preset','name':'carry'}
    entry={'native':native};asyncio.run(controls.input({'robot_id':robot},entry,packet))
    native.send.assert_not_awaited();assert entry['motion_allowed'] is False
    assert all(key not in entry for key in ('keys','input','pending_command'))


@pytest.mark.parametrize('robot',['tank','rosmaster'])
def test_charging_view_uses_passive_read_without_native_control_socket(robot,monkeypatch):
    import homebrain.native_adapters.control as module
    monkeypatch.setattr(module,'connect',Mock(side_effect=AssertionError('Physical native WS opened')))
    controls=Controls.__new__(Controls);controls.lab=lab_with();controls.stationary=AsyncMock()
    socket=object();session={'robot_id':robot};entry={'native':None,'owned':False}
    asyncio.run(controls.mobile(socket,session,entry))
    controls.stationary.assert_awaited_once_with(socket,session,entry);module.connect.assert_not_called()


@pytest.mark.parametrize('action',['enable','record_start','preset','leader','mirror_on'])
def test_direct_native_commands_cannot_bypass_authoritative_admission(action):
    controls=Controls.__new__(Controls);controls.lab=lab_with();controls.require=Mock()
    with pytest.raises(PermissionError,match='Charging'):
        asyncio.run(controls.command({'robot_id':'rosmaster'},{'action':action}))
    controls.require.assert_not_called()


@pytest.mark.parametrize('robot,path',[('tank','/api/fleet/live'),('rosmaster','/api/lab/rosmaster/status')])
def test_stationary_browser_link_only_reads_the_correct_robot(robot,path):
    controls=Controls.__new__(Controls);controls.lab=lab_with()
    controls.lab.native.request.return_value={'robots':{'tank':{'source':'native'}}}
    controls.browser=AsyncMock();socket=SimpleNamespace(send_json=AsyncMock())
    entry={'native':None,'owned':False};asyncio.run(controls.stationary(socket,{'robot_id':robot},entry))
    controls.lab.native.request.assert_awaited_once_with('explorer',path)
    packet=socket.send_json.await_args.args[0]
    assert packet['owner'] is None and packet['data']['read_only'] and packet['data']['robot_id']==robot


@pytest.mark.parametrize('before,after',[('charging','released'),('released','charging'),('released','unavailable')])
def test_changed_authority_closes_only_the_socket_and_rotates_input_proof(before,after):
    controls=Controls.__new__(Controls);controls.lab=lab_with(policy(before));native=SimpleNamespace(send=AsyncMock())
    entry={'native':native,'last_packet':100,'input_epoch':'obsolete'};session={'robot_id':'rosmaster'}
    assert asyncio.run(controls.motion_input(session,entry))==(before=='released')
    if after=='unavailable':controls.lab.native.request.side_effect=OSError('Native unavailable')
    else:controls.lab.native.request.return_value=policy(after)
    asyncio.run(controls.input(session,entry,{'kind':'heartbeat'}))
    socket=SimpleNamespace(send_json=AsyncMock(),close=AsyncMock())
    assert asyncio.run(controls.policy_change(socket,entry)) is True
    assert entry['last_packet']==0 and entry['input_epoch']!='obsolete'
    assert socket.send_json.await_args.args[0]['requires_explicit_enable'] is True
    socket.close.assert_awaited_once();native.send.assert_not_awaited()


@pytest.mark.parametrize('robot,packet',[
    ('tank',{'kind':'key','key':'up','pressed':True}),
    ('rosmaster',{'kind':'input','drive':[1,0,0],'arm':[0,0,0],'pitch':0,'roll':0,'grip':0,'slow':True}),
    ('rosmaster',{'kind':'native_action','action':'arm_mode','mode':'joint'}),
])
def test_intermediate_control_packets_add_no_policy_reads_then_heartbeat_rechecks(robot,packet):
    controls=Controls.__new__(Controls);controls.lab=lab_with(policy('released'))
    native=SimpleNamespace(send=AsyncMock());session={'robot_id':robot}
    entry={'native':native,'rosmaster_profile':'rosmaster_manual','state':{},'last_packet':100,'input_epoch':'obsolete'}
    async def packets():
        assert await controls.motion_input(session,entry)
        for _ in range(50):await controls.input(session,entry,packet)
        assert controls.lab.native.request.await_count==1
        assert native.send.await_count==50
        controls.lab.native.request.return_value=policy()
        await controls.input(session,entry,{'kind':'heartbeat'})
        assert controls.lab.native.request.await_count==2 and native.send.await_count==50
        socket=SimpleNamespace(send_json=AsyncMock(),close=AsyncMock())
        assert await controls.policy_change(socket,entry)
        assert entry['last_packet']==0 and entry['input_epoch']!='obsolete'
        assert socket.send_json.await_args.args[0]['requires_explicit_enable']
        socket.close.assert_awaited_once()
    asyncio.run(packets())


@pytest.mark.parametrize('available',[True,False])
def test_first_intermediate_packet_without_policy_reads_once_and_fails_closed(available):
    controls=Controls.__new__(Controls);controls.lab=lab_with(policy('released'))
    if not available:controls.lab.native.request.side_effect=OSError('Native unavailable')
    native=SimpleNamespace(send=AsyncMock());entry={'native':native};session={'robot_id':'tank'}
    async def packets():
        for _ in range(20):await controls.input(session,entry,{'kind':'key','key':'up','pressed':True})
    asyncio.run(packets())
    assert controls.lab.native.request.await_count==1
    assert entry['motion_allowed'] is available
    assert native.send.await_count==(20 if available else 0)


def test_stop_does_not_depend_on_motion_policy_readback():
    lab=lab_with();lab.journal=SimpleNamespace(profile=Mock())
    lab.native.request.return_value={'status':'accepted'}
    controls=Controls(lab);entry={'native':SimpleNamespace(send=AsyncMock())}
    controls.require=Mock(return_value=entry)
    asyncio.run(controls.command({'session_id':'fixture','robot_id':'rosmaster'},{'action':'stop'}))
    assert not any(call.args[1]=='/api/lab/motion-policy' for call in lab.native.request.await_args_list)
    assert json.loads(entry['native'].send.await_args.args[0])['action']=='stop'


def test_overview_mirrors_native_policy_without_local_config_authority():
    lab=lab_with(policy('released'),['tank','rosmaster'])
    lab.native.observed=AsyncMock(return_value={'data':{},'available':True})
    lab.swarm=SimpleNamespace(registration=lambda:None)
    lab.journal=SimpleNamespace(sessions=lambda:[],profile=lambda *_:None)
    observed=asyncio.run(Lab.overview(lab))['motion_policy']
    assert all(row['motion_allowed'] for row in observed['robots'].values())
    lab.native.request.return_value=policy()
    assert not asyncio.run(Lab.overview(lab))['motion_policy']['robots']['rosmaster']['motion_allowed']
