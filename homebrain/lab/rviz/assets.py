"""Prepare native-view assets from existing verified CAD and finalized captures."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
import yaml
from ...config import ROOT

ASSETS = ROOT/'deployment/rviz'
TYPES = {'scan':'sensor_msgs/msg/LaserScan','scan_rear':'sensor_msgs/msg/LaserScan',
    'rgb':'sensor_msgs/msg/Image','depth':'sensor_msgs/msg/Image','ir':'sensor_msgs/msg/Image',
    'rgb_info':'sensor_msgs/msg/CameraInfo','depth_info':'sensor_msgs/msg/CameraInfo',
    'cloud_display':'sensor_msgs/msg/PointCloud2','imu':'sensor_msgs/msg/Imu',
    'mag':'sensor_msgs/msg/MagneticField','battery':'sensor_msgs/msg/BatteryState',
    'servo_feedback_rad':'sensor_msgs/msg/JointState','odometry':'nav_msgs/msg/Odometry'}


def capture(data, identifier):
    if not re.fullmatch('[0-9a-f]{32}',identifier):raise ValueError('Invalid native capture identity')
    root=(data/'fleet-captures').resolve();folder=root/identifier
    if folder.is_symlink() or not folder.resolve().is_relative_to(root):raise ValueError('Invalid capture path')
    manifest=json.loads((folder/'manifest.json').read_text())
    if manifest.get('phase')!='complete' or not manifest.get('readback',{}).get('passed'):
        raise ValueError('Wait for the authoritative native MCAP save and readback')
    bag=folder/'bag'
    if bag.is_symlink() or not bag.resolve().is_relative_to(folder.resolve()):raise ValueError('Invalid bag path')
    metadata=yaml.safe_load((bag/'metadata.yaml').read_text())['rosbag2_bagfile_information']
    topics=[row['topic_metadata'] for row in metadata['topics_with_message_count'] if row['message_count']]
    from . import sim_replay
    context=manifest.get('sim_observation_context') if manifest.get('domain')=='SIM' else None
    if not topics or not all(sim_replay.observation_topic(row,context) if context else observation_topic(row) for row in topics):
        raise ValueError('RViz replay accepts only native observation topics; actuator/service topics are forbidden')
    files=metadata['relative_file_paths']
    if not files or any(Path(name).name!=name or (bag/name).is_symlink() for name in files):
        raise ValueError('Invalid native bag storage files')
    if context:sim_replay.verify_bag(bag,manifest,files)
    return str(bag),[row['name'] for row in topics]


def observation_topic(row):
    name,kind=row['name'],row['type']
    if name=='/tf_static':return kind=='tf2_msgs/msg/TFMessage'
    if name=='/explorer3/fleet/status':return kind=='std_msgs/msg/String'
    match=re.fullmatch('/explorer3/robots/(tank|rosmaster)/([a-z_]+)',name)
    return bool(match and TYPES.get(match[2])==kind)


def robot(data, destination, lock):
    source=data/'cache/source/mentorpi-t1-cad'
    manifest=json.loads((source/'manifest.json').read_text())
    if lock['cad_revision'] not in json.dumps(manifest):raise ValueError('Native CAD revision changed; retain its owner')
    for row in manifest['files']:
        path=source/row['path']
        if not path.resolve().is_relative_to(source.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError('Native CAD file differs from its pinned manifest')
    description=ET.parse(source/'urdf/tank.xacro').getroot()
    for child in ET.parse(source/'urdf/depth_cam.xacro').getroot():
        if child.tag in {'link','joint'}:description.append(child)
    for child in list(description):
        if child.tag.startswith('{'):description.remove(child)
    for mesh in description.findall('.//mesh'):
        relative=mesh.get('filename').removeprefix('package://mentorpi_description/')
        if Path(relative).is_absolute() or '..' in Path(relative).parts:raise ValueError('Invalid CAD resource')
        mesh.set('filename','file:///assets/mentorpi_description/'+relative)
    (destination/'tank.urdf').write_bytes(ET.tostring(description,encoding='utf-8',xml_declaration=True))
    return str(source)


def configuration(destination, robot_id):
    value=yaml.safe_load((ASSETS/'tank.rviz').read_text())
    manager=value['Visualization Manager']
    if robot_id=='rosmaster':
        manager['Displays']=[row for row in manager['Displays'] if row['Class'] in ('rviz_default_plugins/Image','rviz_default_plugins/PointCloud2')]
        for row in manager['Displays']:
            row['Name']=row['Name'].replace('Tank','ROSMASTER')
            row['Topic']['Value']=row['Topic']['Value'].replace('/tank/','/rosmaster/')
        manager['Global Options']['Fixed Frame']='rosmaster/camera_link'
    for row in manager['Displays']:row['Name']=row['Name'].replace('live ','')
    (destination/'view.rviz').write_text(yaml.safe_dump(value,sort_keys=False))
