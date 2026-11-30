"""Reopen saved SIM observations with their original clock and immutable robot visuals."""
import hashlib
import json
import re
from . import sim_assets

TYPES={'rgb':'sensor_msgs/msg/Image','rgb_info':'sensor_msgs/msg/CameraInfo',
    'depth':'sensor_msgs/msg/Image','depth_info':'sensor_msgs/msg/CameraInfo',
    'scan':'sensor_msgs/msg/LaserScan','scan_rear':'sensor_msgs/msg/LaserScan','imu':'sensor_msgs/msg/Imu',
    'cloud_display':'sensor_msgs/msg/PointCloud2','ground_truth/joint_states':'sensor_msgs/msg/JointState',
    'ground_truth/odometry':'nav_msgs/msg/Odometry'}


def manifest(data,identifier):
    if identifier is None:return None
    if not re.fullmatch('[a-f0-9]{32}',identifier):raise ValueError('Invalid native capture identity')
    base=(data/'fleet-captures').resolve();folder=base/identifier;path=folder/'manifest.json'
    if folder.is_symlink() or not folder.resolve().is_relative_to(base) or path.is_symlink() or path.stat().st_size>2*1024**2:
        raise ValueError('Invalid native capture manifest')
    value=json.loads(path.read_text())
    if value.get('domain')!='SIM':return None
    if value.get('id')!=identifier:raise ValueError('Recorded native capture identity differs from its directory')
    if value.get('phase')!='complete' or not value.get('readback',{}).get('passed'):raise ValueError('Wait for the authoritative native SIM MCAP save and readback')
    context=value.get('sim_observation_context')
    if not isinstance(context,dict) or context.get('kind') not in ('individual','shared') or not all(re.fullmatch('[a-f0-9]{32}',str(context.get(key))) for key in ('world_id','timeline_id')):
        raise ValueError('Invalid recorded native simulation identity')
    robots=context.get('robots')
    if not isinstance(robots,list) or not robots or set(robots)-{'so101','tank','rosmaster'}:raise ValueError('Invalid recorded native simulation robots')
    return value


def observation_topic(row,context):
    if row['name'] in ('/clock','/tf','/homebrain_sim/status'):
        return row['type']=={'/clock':'rosgraph_msgs/msg/Clock','/tf':'tf2_msgs/msg/TFMessage','/homebrain_sim/status':'std_msgs/msg/String'}[row['name']]
    match=re.fullmatch('/homebrain_sim/(individual|shared)/(so101|tank|rosmaster)/([a-z_/]+)',row['name'])
    return bool(match and match[1]==context['kind'] and match[2] in context['robots'] and TYPES.get(match[3])==row['type']
        and not(match[2]=='so101' and match[3] not in ('rgb','rgb_info','ground_truth/joint_states')))


def verify_bag(folder,value,files):
    expected=value.get('bag_files') or {}
    if set(expected)!={'metadata.yaml',*files}:raise ValueError('Saved native SIM bag integrity receipt is missing or incomplete')
    for name,row in expected.items():
        if not re.fullmatch(r'(metadata.yaml|bag_[0-9]+\.mcap)',name):raise ValueError('Invalid recorded SIM bag resource')
        path=folder/name
        if path.is_symlink() or path.stat().st_size!=row['bytes']:raise ValueError('Saved native SIM bag size changed')
        with path.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
        if digest!=row['sha256']:raise ValueError('Saved native SIM bag differs from its authoritative SHA256 receipt')


def prepare(folder,data,value,selected):
    context=value['sim_observation_context'];root=f"homebrain_sim/{context['kind']}/w_{context['world_id']}/t_{context['timeline_id']}"
    if selected not in context['robots']:raise ValueError('Selected robot is absent from the recorded simulation')
    path=data/'fleet-captures'/value['id']/'robot-visuals.zip';description=value.get('visual_description') or {}
    if description.get('file')!='robot-visuals.zip' or path.is_symlink() or path.stat().st_size>32*1024**2:raise ValueError('Saved native simulation visuals are unavailable')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=description.get('sha256'):raise ValueError('Saved native simulation visuals differ from their capture receipt')
    sim_assets.extract(folder,raw,context['world_id'],context['model_sha256'])
    sim_assets.config(folder,context['kind'],root,context['robots'],selected)
    return {key:context[key] for key in ('kind','world_id','timeline_id','robots','model_sha256','fixed_frame')}
