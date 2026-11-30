"""Actual localhost/domain74 DDS reader. No hardware endpoints or command topics."""
import argparse,hashlib,json,signal,threading,time
from pathlib import Path
import numpy as np
import rclpy
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
from sensor_msgs.msg import Image,CameraInfo,LaserScan,Imu,JointState,PointCloud2
from nav_msgs.msg import Odometry
from rosgraph_msgs.msg import Clock
from tf2_msgs.msg import TFMessage
from std_msgs.msg import String

parser=argparse.ArgumentParser();parser.add_argument('--kind',required=True);parser.add_argument('--world',required=True);parser.add_argument('--timeline',required=True);parser.add_argument('--seconds',type=int,default=180);args=parser.parse_args()
root=f'homebrain_sim/{args.kind}/w_{args.world}/t_{args.timeline}';prefix='/homebrain_sim/'+args.kind
done=threading.Event();report={'scope':'Actual ROSJazzy DDS observation transport/domain74 with an existing native simulator; no actuator publishers/subscriptions','root':root,'topics':{},'errors':[],'clock_ns':[],'joint_samples':{},'last_observer_status':None}
rclpy.init(args=[]);node=rclpy.create_node('homebrain_sim_acceptance_reader',enable_rosout=False,start_parameter_services=False)
subscriptions=[];required=set()
for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:done.set())


def receive(topic,message):
    row=report['topics'].setdefault(topic,{'count':0});row['count']+=1
    if hasattr(message,'header'):
        header=message.header;row['frame_id']=header.frame_id;row['last_stamp_ns']=header.stamp.sec*10**9+header.stamp.nanosec
        if not header.frame_id.startswith(root+'/'):report['errors'].append('Foreign observation frame: '+header.frame_id)
    if isinstance(message,Image):
        row.update(width=message.width,height=message.height,encoding=message.encoding,bytes=len(message.data),sha256=hashlib.sha256(bytes(message.data)).hexdigest())
    if isinstance(message,LaserScan):
        values=np.asarray(message.ranges);row.update(beams=len(values),finite=int(np.isfinite(values).sum()),range_min=message.range_min,range_max=message.range_max)
        if len(values) not in (449,666):report['errors'].append('Unexpected planar beam count')
    if isinstance(message,PointCloud2):row.update(points=message.width,point_step=message.point_step)
    if isinstance(message,JointState):report['joint_samples'].setdefault(topic,[]).append({'stamp_ns':row['last_stamp_ns'],'names':list(message.name),'position':list(message.position)})
    if isinstance(message,Clock):
        stamp=message.clock.sec*10**9+message.clock.nanosec
        if report['clock_ns'] and stamp<report['clock_ns'][-1]:report['errors'].append('Clock reversal within one native context')
        report['clock_ns'].append(stamp)
    if isinstance(message,TFMessage):
        row['transforms']=len(message.transforms)
        for item in message.transforms:
            if item.header.frame_id!=root+'/world' or not item.child_frame_id.startswith(root+'/'):report['errors'].append('Foreign TF frame')
            if any(word in item.child_frame_id for word in ('task_cube','target_box','evaluator')):report['errors'].append('Evaluator object TF leaked')
    if isinstance(message,String):
        value=json.loads(message.data);report['last_observer_status']=value
        if value['world_id']!=args.world or value['timeline_id']!=args.timeline or value['physical_actuators'] or not value['use_sim_time']:report['errors'].append('Observer context or isolation mismatch')


def subscribe(topic,kind,info=False):
    qos=QoSProfile(depth=100 if kind is TFMessage else 2,reliability=ReliabilityPolicy.RELIABLE if info or kind in (Clock,TFMessage,String) else ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL if info else DurabilityPolicy.VOLATILE)
    subscriptions.append(node.create_subscription(kind,topic,lambda message:receive(topic,message),qos));required.add(topic)


for robot in ('so101','rosmaster','tank'):
    for key,kind in [('rgb',Image),('rgb_info',CameraInfo),('ground_truth/joint_states',JointState)]:subscribe(prefix+'/'+robot+'/'+key,kind,key.endswith('_info'))
    if robot!='so101':
        for key,kind in [('depth',Image),('depth_info',CameraInfo),('scan',LaserScan),('imu',Imu),('cloud_display',PointCloud2),('ground_truth/odometry',Odometry)]:subscribe(prefix+'/'+robot+'/'+key,kind,key.endswith('_info'))
subscribe(prefix+'/rosmaster/scan_rear',LaserScan)
for topic,kind in [('/clock',Clock),('/tf',TFMessage),('/homebrain_sim/status',String)]:subscribe(topic,kind)
try:
    end=time.monotonic()+args.seconds;next_save=0
    while not done.is_set() and time.monotonic()<end:
        rclpy.spin_once(node,timeout_sec=.1)
        if time.monotonic()>=next_save:
            Path('/result/progress.json').write_text(json.dumps(report,indent=2));next_save=time.monotonic()+1
    missing=required-set(report['topics']);report['missing_topics']=sorted(missing);report['graph_topics']=node.get_topic_names_and_types()
    if any(name.startswith('/explorer3/') or any(key in name for key in ('cmd_vel','arm_goal','servo_targets')) for name,_ in report['graph_topics']):report['errors'].append('Physical or command topics visible in isolated domain')
    report['status']='PASS_ACTUAL_DOMAIN74_NATIVE_SENSOR_DDS_CLOCK_TF' if not missing and not report['errors'] else 'INCOMPLETE_DDS_OBSERVATION_CHECK'
finally:
    Path('/result/report.json').write_text(json.dumps(report,indent=2));node.destroy_node()
    if rclpy.ok():rclpy.shutdown()
