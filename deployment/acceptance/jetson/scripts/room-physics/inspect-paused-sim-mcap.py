"""Official saved-bag readback of a paused native world, without nodes or network."""
import hashlib
import json
from pathlib import Path
import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

root=Path('/capture');manifest=json.loads((root/'manifest.json').read_text());context=manifest['sim_observation_context']
assert manifest['phase']=='complete' and manifest['readback']['passed'] and manifest['domain']=='SIM'
assert manifest['training_eligible'] is False and manifest['capture_class']=='TECHNICAL' and manifest['recording_actor']=='codex_agent'
assert manifest['motion_commands_sent']==0 and manifest['physical_actuators']==[] and manifest['native_recording_contexts']==[]
assert context['initial_native_state']['simulation_time_ns']==0
prefix=f"homebrain_sim/{context['kind']}/w_{context['world_id']}/t_{context['timeline_id']}/";counts={};clocks=[];states=[];shapes={}


def observe(topic,message,received):
    counts[topic]=counts.get(topic,0)+1;assert received>10**18
    if hasattr(message,'header'):
        assert message.header.frame_id.startswith(prefix)
        assert message.header.stamp.sec==0 and message.header.stamp.nanosec==0
    if topic=='/clock':clocks.append(message.clock.sec*10**9+message.clock.nanosec)
    if topic=='/tf':
        assert message.transforms
        assert all(t.header.frame_id==prefix+'world' and t.child_frame_id.startswith(prefix) and t.header.stamp.sec==0 and t.header.stamp.nanosec==0 for t in message.transforms)
    if topic.endswith('/ground_truth/joint_states'):
        robot=topic.split('/')[3];expected=context['initial_native_state']['robots'][robot]['joints']
        assert list(message.name)==expected['names'];assert np.max(np.abs(np.asarray(message.position)-expected['position']))<1e-12;states.append(topic)
    if topic.endswith(('/rgb','/depth')):
        assert message.height*message.step==len(message.data);shapes[topic]=[message.width,message.height,message.encoding]
    if topic.endswith(('/scan','/scan_rear')):assert len(message.ranges)==(449 if '/tank/' in topic else 666)
    if topic=='/homebrain_sim/status':
        value=json.loads(message.data);assert value['world_id']==context['world_id'] and value['timeline_id']==context['timeline_id'] and value['simulation_time_ns']==0
        assert value['paused_state_heartbeat_wall_hz']==1 and not value['physical_actuators'] and not value['native_recording']['active']


for name,receipt in manifest['bag_files'].items():
    path=root/'bag'/name;assert path.stat().st_size==receipt['bytes']
    with path.open('rb') as handle:assert hashlib.file_digest(handle,'sha256').hexdigest()==receipt['sha256']
reader=rosbag2_py.SequentialReader();reader.open(rosbag2_py.StorageOptions(uri='/capture/bag',storage_id='mcap'),rosbag2_py.ConverterOptions('cdr','cdr'))
types={row.name:row.type for row in reader.get_all_topics_and_types()}
while reader.has_next():
    topic,raw,received=reader.read_next();observe(topic,deserialize_message(raw,get_message(types[topic])),received)
assert counts==manifest['readback']['counts'] and set(counts)==set(manifest['streams'])
assert clocks and set(clocks)=={0} and states
result={'status':'PASS_ACTUAL_PAUSED_NATIVE_MCAP_ALL_TOPICS_ORIGINAL_ZERO_TIME','capture_id':manifest['id'],'world_id':context['world_id'],'timeline_id':context['timeline_id'],'counts':counts,'source_clock_ns_values':[0],'state_messages_matching_initial_native_measurements':len(states),'image_shapes':shapes,'bag_integrity_verified':True,'physical_motion_verified':False,'no_live_simulator_or_publishers':True,'quality':json.loads((root/'quality.json').read_text())}
Path('/result/report.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({key:result[key] for key in ['status','capture_id','state_messages_matching_initial_native_measurements']}))
