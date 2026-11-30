"""Bounded observation-only DDS check of actual saved SIM replay on domain75."""
import json
import os
import time
from pathlib import Path
import rclpy
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
from rosidl_runtime_py.utilities import get_message

assert os.environ['ROS_DOMAIN_ID']=='75' and os.environ['ROS_LOCALHOST_ONLY']=='1'
manifest=json.loads(Path('/capture/manifest.json').read_text());context=manifest['sim_observation_context']
original=json.loads(Path('/capture/clock-status.json').read_text());allowed={row['simulation_time_ns'] for row in original['clock']}
frame=f"homebrain_sim/{context['kind']}/w_{context['world_id']}/t_{context['timeline_id']}"
counts={};clocks=[];publishers=[];errors=[];subscriptions=[]
rclpy.init(args=[]);node=rclpy.create_node('homebrain_saved_sim_replay_check',enable_rosout=False,start_parameter_services=False)


def receive(topic,message):
    counts[topic]=counts.get(topic,0)+1
    if hasattr(message,'header') and not message.header.frame_id.startswith(frame+'/'):errors.append('foreign frame')
    if topic=='/clock':
        stamp=message.clock.sec*10**9+message.clock.nanosec;clocks.append(stamp)
        if stamp not in allowed:errors.append('replay synthesized or altered the recorded clock')
    if topic=='/tf' and any(t.header.frame_id!=frame+'/world' or not t.child_frame_id.startswith(frame+'/') for t in message.transforms):errors.append('foreign TF')
    if topic=='/homebrain_sim/status':
        value=json.loads(message.data)
        if value['world_id']!=context['world_id'] or value['timeline_id']!=context['timeline_id'] or value['physical_actuators']:errors.append('foreign context')


for topic,row in manifest['streams'].items():
    info=topic.endswith('_info');qos=QoSProfile(depth=10,reliability=ReliabilityPolicy.RELIABLE if info else ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL if info else DurabilityPolicy.VOLATILE)
    subscriptions.append(node.create_subscription(get_message(row['type']),topic,lambda message,key=topic:receive(key,message),qos))
try:
    until=time.monotonic()+18;next_graph=0
    while time.monotonic()<until:
        rclpy.spin_once(node,timeout_sec=.1)
        if time.monotonic()>=next_graph:
            infos=node.get_publishers_info_by_topic('/clock');publishers.append([{'node':row.node_name,'gid':list(row.endpoint_gid)} for row in infos]);next_graph=time.monotonic()+1
    graph=node.get_topic_names_and_types();missing=set(manifest['streams'])-set(counts)
    report={'status':'INCOMPLETE_DDS_REPLAY_CHECK','capture_id':manifest['id'],'counts':counts,'missing':sorted(missing),
        'clock_ns':clocks,'recorded_clock_membership_verified':True,'clock_publishers':publishers,'graph':graph,'errors':errors,
        'scope':'Actual saved MCAP replay, no live simulator or physical endpoints; one original recorded /clock publisher'}
    Path('/result/report.json').write_text(json.dumps(report,indent=2)+'\n')
    assert not missing and not errors,(missing,errors)
    assert clocks and any(len(row)==1 for row in publishers) and all(len(row)<=1 for row in publishers),'Expected one recorded-clock publisher'
    assert not any(name.startswith('/explorer3/') or any(word in name for word in ('cmd_vel','servo_targets','arm_goal')) for name,_ in graph)
    report['status']='PASS_ACTUAL_SAVED_SIM_DDS_REPLAY_DOMAIN75_ORIGINAL_CLOCK'
    Path('/result/report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':report['status'],'topics':len(counts),'clock_samples':len(clocks)}))
finally:
    node.destroy_node();rclpy.shutdown()
