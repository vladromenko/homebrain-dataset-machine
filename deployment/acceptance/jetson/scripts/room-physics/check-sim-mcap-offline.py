"""Offline serialization/readback fixture only; no native worker or DDS evidence."""
import json
from pathlib import Path
import numpy as np
import cv2
import rclpy
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from tf2_msgs.msg import TFMessage
from explorer4.sim import ros_messages as messages
from explorer4.sim.ros_capture import Recorder
from explorer4.sim.ros_capture_contract import frame,topics


def fixture():
    metadata=json.loads(Path('/fixture/metadata.json').read_text())
    context={'kind':'shared','world_id':metadata['world_id'],'timeline_id':metadata['timeline_id'],
        'robots':list(metadata['robots']),'model_sha256':metadata['model_sha256']}
    manifest={'id':'e'*32,'phase':'recording','domain':'SIM','capture_class':'TECHNICAL','training_eligible':False,
        'recording_actor':'codex_agent','sim_observation_context':context,'evidence_scope':'SYNTHETIC_OFFLINE_CONVERSION_FIXTURE_NOT_NATIVE_RECORDING'}
    root=Path('/capture');(root/'manifest.json').write_text(json.dumps(manifest));return metadata,context,root,manifest


def send(recorder,metadata,context,stamp):
    root=frame(context);clock=Clock();clock.clock.sec=stamp//10**9;clock.clock.nanosec=stamp%10**9;recorder.receive('/clock',clock)
    transforms=[]
    for robot,row in metadata['robots'].items():
        prefix=f'/homebrain_sim/shared/{robot}/';rgb=cv2.cvtColor(cv2.imread('/fixture/'+robot+'__rgb.png'),cv2.COLOR_BGR2RGB)
        recorder.receive(prefix+'rgb',messages.image(root,robot,row,rgb,stamp));recorder.receive(prefix+'rgb_info',messages.camera_info(root,robot,row,stamp))
        recorder.receive(prefix+'ground_truth/joint_states',messages.joint_state(root,robot,row,stamp));transforms.extend(messages.transforms(root,robot,row,stamp))
        if robot!='so101':
            depth=np.full(rgb.shape[:2],1.,np.float32);recorder.receive(prefix+'depth',messages.image(root,robot,row,depth,stamp,depth=True))
            recorder.receive(prefix+'depth_info',messages.camera_info(root,robot,row,stamp));recorder.receive(prefix+'cloud_display',messages.cloud(root,robot,row,depth,stamp))
            recorder.receive(prefix+'imu',messages.imu(root,robot,row,stamp));recorder.receive(prefix+'ground_truth/odometry',messages.odometry(root,robot,row,stamp))
            for key,scan in row['scans'].items():recorder.receive(prefix+key,messages.scan(root,robot,scan,np.ones(scan['count'],np.float32),stamp,.05))
    recorder.receive('/tf',TFMessage(transforms=transforms))
    recorder.receive('/homebrain_sim/status',String(data=json.dumps({'domain':'SIM','world_id':context['world_id'],'timeline_id':context['timeline_id'],'phase':'observing',
        'native_recording':{'active':True,'group_episode_id':'d'*32,'evidence_scope':'synthetic_fixture'}})))


metadata,context,root,manifest=fixture();rclpy.init(args=[])
try:
    recorder=Recorder(root,manifest)
    for stamp in (0,50_000_000):send(recorder,metadata,context,stamp)
    recorder.node.destroy_node();recorder.writer=None;recorder.finish(.1)
    saved=json.loads((root/'manifest.json').read_text());assert saved['phase']=='complete' and saved['use_sim_time']
    assert set(saved['readback']['counts'])==set(topics(context)) and all(v==2 for v in saved['readback']['counts'].values())
    views=json.loads((root/'replay.json').read_text());assert 'so101/rgb' in views['frames'][0]['views']
    assert views['frames'][0]['views']['so101/rgb']['source_timestamp_ns']==0
    print(json.dumps({'status':'PASS_OFFLINE_SIM_MCAP_CONVERSION_FIXTURE_ONLY','topics':len(saved['streams']),'messages':sum(saved['readback']['counts'].values()),'native_hardware_or_simulation_proof':False}))
finally:rclpy.shutdown()
