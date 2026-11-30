"""Software boundary evidence, separate from actual native RViz/browser qualification."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
import yaml
from fastapi import HTTPException
from starlette.datastructures import URL
from homebrain.lab.rviz import assets, transport
from homebrain.lab.rviz.manager import Manager
from homebrain.lab.rviz.session import Session


def test_asset_proxy_is_fixed_origin_and_cannot_expose_native_control_or_local_files():
    assert transport.upstream('core/rfb.js')=='http://127.0.0.1:6087/core/rfb.js'
    for value in ('../config.local.json','core/../../etc/passwd','http://evil.example/core/rfb.js','vnc_lite.html','websockify','core/%2e%2e/file'):
        with pytest.raises(HTTPException):transport.upstream(value)


@pytest.mark.parametrize('name,kind',[
    ('/explorer3/robots/tank/cmd_vel','geometry_msgs/msg/Twist'),
    ('/explorer3/robots/tank/scan','geometry_msgs/msg/Twist'),
    ('/tf_static','std_msgs/msg/String'),('/elsewhere/scan','sensor_msgs/msg/LaserScan'),
    ('/explorer3/robots/tank/scan/extra','sensor_msgs/msg/LaserScan')])
def test_replay_rejects_command_topics_wrong_types_and_foreign_namespaces(name,kind):
    assert not assets.observation_topic({'name':name,'type':kind})


def test_replay_requires_authoritative_save_and_accepts_only_observation_schema(tmp_path):
    identifier='a'*32;folder=tmp_path/'fleet-captures'/identifier;bag=folder/'bag';bag.mkdir(parents=True)
    path=folder/'manifest.json';path.write_text(json.dumps({'phase':'recording'}))
    with pytest.raises(ValueError,match='authoritative'):assets.capture(tmp_path,identifier)
    path.write_text(json.dumps({'phase':'complete','readback':{'passed':True}}))
    metadata={'rosbag2_bagfile_information':{'topics_with_message_count':[{'message_count':3,'topic_metadata':{'name':'/explorer3/robots/tank/scan','type':'sensor_msgs/msg/LaserScan'}}],'relative_file_paths':['bag_0.mcap']}}
    (bag/'metadata.yaml').write_text(yaml.safe_dump(metadata));(bag/'bag_0.mcap').write_bytes(b'fixture')
    assert assets.capture(tmp_path,identifier)==(str(bag),['/explorer3/robots/tank/scan'])
    metadata['rosbag2_bagfile_information']['relative_file_paths']=['../outside.mcap']
    (bag/'metadata.yaml').write_text(yaml.safe_dump(metadata))
    with pytest.raises(ValueError,match='storage'):assets.capture(tmp_path,identifier)


@pytest.mark.parametrize('cookie,origin,host',[
    ('','http://localhost','localhost'),('secret','https://evil.example','localhost'),
    ('secret','http://evil.example','evil.example')])
def test_rfb_rejects_missing_auth_cross_origin_and_untrusted_host(cookie,origin,host,monkeypatch):
    socket=SimpleNamespace(url=URL('ws://'+host+'/lab/rviz/websockify'),cookies={'homebrain':cookie},headers={'origin':origin},close=AsyncMock(),accept=AsyncMock())
    manager=SimpleNamespace(active=lambda:True,status=lambda:{'session_id':'a'})
    asyncio.run(transport.stream(socket,manager,'secret',None))
    socket.close.assert_awaited_once_with(code=4403);socket.accept.assert_not_awaited()


def test_owned_container_has_no_devices_and_replay_uses_separate_domain(tmp_path):
    lock=json.loads((assets.ASSETS/'lock.json').read_text())
    request={'folder':str(tmp_path),'session_id':'a'*32,'lock':lock,'cad':'/verified-cad','bag':None}
    live=Session(request).container_args();assert 'ROS_DOMAIN_ID=73' in live
    assert not any('/dev/' in arg or 'X0' in arg or 'privileged' in arg for arg in live)
    assert '--read-only' in live and '--cap-drop' in live and lock['image'] in live
    request['bag']='/saved/bag';replay=Session(request).container_args()
    assert 'ROS_DOMAIN_ID=75' in replay and 'ROS_DOMAIN_ID=73' not in replay
    assert 'type=bind,src=/saved/bag,dst=/capture,readonly' in replay


def test_optional_viewer_yields_to_training_and_preserves_existing_memory_reserve(tmp_path):
    lab=SimpleNamespace(config={'runtime':str(tmp_path),'min_available_gb':8})
    manager=Manager(lab);manager.active=lambda:True;manager.close=AsyncMock()
    async def exercise():
        await manager.observe({'profile':'Recording','available_gib':8.2,'reservation_gib':8})
        manager.close.assert_not_awaited()
        await manager.observe({'profile':'Recording','available_gib':7.9,'reservation_gib':8})
        manager.close.assert_awaited_once_with('yielding_to_native_resources')
        manager.close.reset_mock()
        await manager.observe({'profile':'Training','available_gib':12,'reservation_gib':8})
        manager.close.assert_awaited_once_with('yielding_to_native_resources')
    asyncio.run(exercise())


def test_reconnect_cannot_attach_to_a_different_native_view_session():
    socket=SimpleNamespace(url=URL('ws://localhost/lab/rviz/websockify'),cookies={'homebrain':'secret'},headers={'origin':'http://localhost'},query_params={'session':'obsolete'},close=AsyncMock(),accept=AsyncMock())
    manager=SimpleNamespace(active=lambda:True,status=lambda:{'session_id':'new'})
    asyncio.run(transport.stream(socket,manager,'secret',None))
    socket.close.assert_awaited_once_with(code=4403);socket.accept.assert_not_awaited()


def test_expiring_auth_stops_rfb_without_stopping_or_commanding_hardware():
    auth=SimpleNamespace(trusted=lambda url:True,authorized=lambda *_:False)
    socket=SimpleNamespace(url=URL('ws://localhost/lab/rviz/websockify'),cookies={'homebrain':'expired'},headers={'origin':'http://localhost'},query_params={'session':'a'})
    manager=SimpleNamespace(active=lambda:True,status=lambda:{'session_id':'a'},touch=lambda:pytest.fail('Expired view cannot renew'))
    asyncio.run(transport.expiry(socket,manager,'secret',auth))


def test_viewer_model_release_does_not_create_a_native_controller_transition(tmp_path,monkeypatch):
    from unittest.mock import Mock
    from homebrain.lab.workload import yield_inference
    lab=SimpleNamespace(config={'runtime':str(tmp_path)},journal=SimpleNamespace(profile=Mock()))
    monkeypatch.setattr('homebrain.process.stop',lambda *_:None)
    monkeypatch.setattr('homebrain.process.identity',lambda *_:None)
    asyncio.run(yield_inference(lab,native_transition=False));lab.journal.profile.assert_not_called()
    asyncio.run(yield_inference(lab));lab.journal.profile.assert_called_once()
    assert lab.journal.profile.call_args.args[0]=='native_compute_grace'
