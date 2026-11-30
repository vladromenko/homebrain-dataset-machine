"""Read actual saved SIM MCAP without a ROS node or network; join native camera state."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

ROOT=Path('/capture');manifest=json.loads((ROOT/'manifest.json').read_text())
context=manifest['sim_observation_context'];frame=f"homebrain_sim/{context['kind']}/w_{context['world_id']}/t_{context['timeline_id']}"
samples={row['observation_timestamp_ns']:row for row in map(json.loads,Path('/episode/research.jsonl').read_text().splitlines())}
stats={};clocks=[];joints=[];statuses=[];matches=[]
selected=context['robots'][0] if context['kind']=='individual' else 'so101'


def observe_joints(topic,message,stamp):
    if not topic.endswith('/'+selected+'/ground_truth/joint_states'):return
    joints.append({'source_ns':stamp,'names':list(message.name),'position':list(message.position)})
    sample=samples.get(stamp+1)
    if sample is None:return
    row={'source_ns':stamp,'native_ns':stamp+1,'robot':selected}
    if selected=='so101':
        row['maximum_joint_error_deg']=float(np.max(np.abs(np.rad2deg(message.position[:5])-sample['observation.state'][:5])))
    else:
        row['maximum_base_pose_error']=float(np.max(np.abs(np.asarray(message.position[:3])-sample['simulator_diagnostics']['pose'])))
        row['base_pose_scope']='Privileged native simulation diagnostics, outside policy observations; no physical encoder claim'
        assert row['maximum_base_pose_error']<1e-8
        if selected=='rosmaster':
            servo=np.rad2deg(message.position[3:8])+90.;servo[0]=90.-np.rad2deg(message.position[3])
            row['maximum_joint_error_deg']=float(np.max(np.abs(servo-sample['observation.state'][3:8])))
            row['arm_coordinate_conversion']='Native RosmasterPickPlace.from_radians: +90degree offset and first-axis sign inversion; gripper/mimic joints excluded from this degree comparison'
    if 'maximum_joint_error_deg' in row:assert row['maximum_joint_error_deg']<1e-4
    matches.append(row)


def observe(topic,message,received):
    row=stats.setdefault(topic,{'count':0,'frame_ids':set(),'source_ns':[],'host_ns':[],'image_hashes':set(),'shapes':set()});row['count']+=1;row['host_ns'].append(received)
    if hasattr(message,'header'):
        stamp=message.header.stamp.sec*10**9+message.header.stamp.nanosec
        assert message.header.frame_id.startswith(frame+'/');row['frame_ids'].add(message.header.frame_id);row['source_ns'].append(stamp)
    if topic.endswith('/rgb') or topic.endswith('/depth'):
        assert len(message.data)==message.height*message.step
        row['image_hashes'].add(hashlib.sha256(bytes(message.data)).hexdigest());row['shapes'].add((message.width,message.height,message.encoding))
    if '/scan' in topic:
        assert len(message.ranges)==(449 if '/tank/' in topic else 666)
        assert not any(math.isnan(value) or value<message.range_min for value in message.ranges)
        row['shapes'].add((len(message.ranges),))
    if topic=='/clock':clocks.append(message.clock.sec*10**9+message.clock.nanosec)
    if topic=='/tf':assert all(t.header.frame_id==frame+'/world' and t.child_frame_id.startswith(frame+'/') for t in message.transforms)
    if topic=='/homebrain_sim/status':
        value=json.loads(message.data);assert value['world_id']==context['world_id'] and value['timeline_id']==context['timeline_id']
        assert value['use_sim_time'] and not value['physical_actuators'];statuses.append(value)
    if topic.endswith('/ground_truth/joint_states'):observe_joints(topic,message,stamp)


def summarize(row):
    result={key:value for key,value in row.items() if key not in ('source_ns','host_ns','image_hashes','frame_ids','shapes')}
    result.update(frame_ids=sorted(row['frame_ids']),shapes=sorted(row['shapes']),distinct_image_hashes=len(row['image_hashes']))
    for key in ('source_ns','host_ns'):
        values=row[key];deltas=np.diff(values)
        result[key]={'first':values[0] if values else None,'last':values[-1] if values else None,'regressions':int((deltas<0).sum()),'duplicates':int((deltas==0).sum())}
    return result


assert manifest['phase']=='complete' and manifest['readback']['passed'] and manifest['domain']=='SIM'
for name,row in manifest['bag_files'].items():
    path=ROOT/'bag'/name;assert path.stat().st_size==row['bytes']
    with path.open('rb') as handle:assert hashlib.file_digest(handle,'sha256').hexdigest()==row['sha256']
reader=rosbag2_py.SequentialReader();reader.open(rosbag2_py.StorageOptions(uri='/capture/bag',storage_id='mcap'),rosbag2_py.ConverterOptions('cdr','cdr'))
types={row.name:row.type for row in reader.get_all_topics_and_types()}
while reader.has_next():
    topic,raw,received=reader.read_next();observe(topic,deserialize_message(raw,get_message(types[topic])),received)
assert {key:row['count'] for key,row in stats.items()}==manifest['readback']['counts'] and set(stats)==set(manifest['streams'])
assert clocks and all(b>=a for a,b in zip(clocks,clocks[1:])) and statuses
assert len({row['source_ns'] for row in matches})>=3,'Not enough distinct actual MCAP/native state joins'
assert all(value>10**18 for row in stats.values() for value in row['host_ns'])
report={'status':'PASS_ACTUAL_SIM_MCAP_OFFICIAL_READBACK_AND_NATIVE_STATE_JOIN','capture_id':manifest['id'],
    'scope':'Network disabled; saved actual native DDS recording. No publishers, live worker, actuators or synthetic sensor fixtures.',
    'topics':{topic:summarize(row) for topic,row in stats.items()},'clock_ns':clocks,'joint_samples':joints,'native_state_matches':matches,
    'native_recording_contexts':manifest['native_recording_contexts'],'world_id':context['world_id'],'timeline_id':context['timeline_id'],
    'bag_integrity_verified':True,'quality':json.loads((ROOT/'quality.json').read_text()),'physical_motion_verified':False}
Path('/result/report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'topics':len(stats),'messages':sum(row['count'] for row in stats.values()),'matched_states':len(matches),'maximum_joint_error_deg':max((row['maximum_joint_error_deg'] for row in matches if 'maximum_joint_error_deg' in row),default=None),'maximum_base_pose_error':max((row['maximum_base_pose_error'] for row in matches if 'maximum_base_pose_error' in row),default=None)}))
