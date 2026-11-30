"""Saved-clock/asset integrity boundaries; fixture files do not prove actual RViz replay."""
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest
import yaml
from homebrain.lab.rviz import sim_replay,assets
from test_rviz_sim_boundary import archive


def saved(tmp_path):
    ident='a'*32;folder=tmp_path/'fleet-captures'/ident;bag=folder/'bag';bag.mkdir(parents=True)
    context={'kind':'shared','world_id':'b'*32,'timeline_id':'c'*32,'robots':['so101'],'model_sha256':'d'*64,
        'fixed_frame':'homebrain_sim/shared/w_'+('b'*32)+'/t_'+('c'*32)+'/world'}
    visual={'schema':'explorer.sim-visual-description.v1','domain':'SIM','world_id':context['world_id'],'model_sha256':context['model_sha256']}
    raw=archive({'manifest.json':json.dumps(visual),'so101.urdf':'<robot name="software_fixture"><link name="base"/></robot>'});(folder/'robot-visuals.zip').write_bytes(raw)
    topic_rows=[{'name':'/clock','type':'rosgraph_msgs/msg/Clock'},{'name':'/tf','type':'tf2_msgs/msg/TFMessage'},
        {'name':'/homebrain_sim/shared/so101/rgb','type':'sensor_msgs/msg/Image'}]
    meta={'rosbag2_bagfile_information':{'topics_with_message_count':[{'message_count':2,'topic_metadata':row} for row in topic_rows],'relative_file_paths':['bag_0.mcap']}}
    (bag/'metadata.yaml').write_text(yaml.safe_dump(meta));(bag/'bag_0.mcap').write_bytes(b'software fixture, not a valid MCAP')
    value={'id':ident,'domain':'SIM','phase':'complete','readback':{'passed':True},'sim_observation_context':context,
        'visual_description':{'file':'robot-visuals.zip','sha256':hashlib.sha256(raw).hexdigest()},
        'bag_files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in bag.iterdir()}}
    (folder/'manifest.json').write_text(json.dumps(value));return value,folder


def test_sim_replay_reopens_immutable_robot_assets_without_a_live_simulator(tmp_path):
    value,folder=saved(tmp_path);assert sim_replay.manifest(tmp_path,value['id'])==value
    destination=tmp_path/'view';destination.mkdir();result=sim_replay.prepare(destination,tmp_path,value,'so101')
    assert result['world_id']==value['sim_observation_context']['world_id'] and result['fixed_frame'].endswith('/world')
    assert (destination/'models/so101.urdf').read_text().startswith('<robot')
    bag,topics=assets.capture(tmp_path,value['id']);assert bag==str(folder/'bag') and '/clock' in topics
    with (folder/'bag/bag_0.mcap').open('ab') as handle:handle.write(b'changed')
    with pytest.raises(ValueError,match='size changed'):assets.capture(tmp_path,value['id'])


def test_sim_replay_does_not_relabel_physical_topics_or_accept_wrong_world_assets(tmp_path):
    value,folder=saved(tmp_path);context=value['sim_observation_context']
    for name,kind in [('/explorer3/robots/tank/rgb','sensor_msgs/msg/Image'),('/homebrain_sim/shared/so101/cmd_vel','geometry_msgs/msg/Twist'),
        ('/homebrain_sim/individual/so101/rgb','sensor_msgs/msg/Image'),('/homebrain_sim/shared/so101/depth','sensor_msgs/msg/Image')]:
        assert not sim_replay.observation_topic({'name':name,'type':kind},context)
    (folder/'robot-visuals.zip').write_bytes(b'changed');destination=tmp_path/'view';destination.mkdir()
    with pytest.raises(ValueError,match='differ'):sim_replay.prepare(destination,tmp_path,value,'so101')


def test_recorded_sim_clock_is_replayed_once_while_real_bags_keep_their_synthesized_clock():
    path=assets.ASSETS/'container.py';spec=importlib.util.spec_from_file_location('rviz_container_fixture',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    simulated=module.play_args({'simulation_replay':{'kind':'shared'},'topics':['/clock','/tf']})
    physical=module.play_args({'topics':['/tf_static']})
    assert '--clock' not in simulated and simulated.count('/clock')==1
    assert '--clock' in physical and physical[physical.index('--clock')+1]=='20'
    assert '--topics' in simulated and '--disable-keyboard-controls' in simulated
