"""Nonphysical native boundary for isolated browser route/state tests."""
import json
import asyncio
from types import SimpleNamespace
import cv2
import numpy as np
from homebrain.native_adapters.control import Controls
from .motion_policy_fixture import policy as fixture_motion_policy


class FixtureNative:
    def __init__(self):
        self.calls=[];self.controlled=False;self.recording=False;self.finished=False;self.owner=None;self.active_operation=None;self.generation=7
        self.lidar_state='fresh'
        self.motion_states={'tank':'released','rosmaster':'released'};self.motion_policy_unavailable=False
        self.input_mode=None;self.manual_sequence=-1;self.require_neutral=False
        self.dataset_catalog=fixture_recording_datasets();self.dataset_id='ds_'+'a'*16
        self.mobile_sequence=0;self.archives=[];self.collections={};self.operations={}
        self.mobile={'robot':None,'phase':'idle','session_id':None,'episode_id':None,'last_episode_id':None,'native_owner':None,'collection_id':None}
        image=np.zeros((480,640,3),dtype=np.uint8)
        cv2.putText(image,'FIXTURE - NOT HARDWARE',(30,220),cv2.FONT_HERSHEY_SIMPLEX,.9,(150,240,180),2)
        self.jpeg=cv2.imencode('.jpg',image)[1].tobytes()

    def studio(self):
        controlled=self.controlled and not self.mobile['robot'];recording=self.recording and not self.mobile['robot'];finished=self.finished and not self.mobile['robot']
        receipt=getattr(self,'project_receipt',None) or {'dataset_id':self.dataset_id,'session_id':'fixture-native','episode_id':'fixture-episode',
                 'status':'complete','source':'synthetic_test','test_only':True}
        return {'hardware_stop_generation':self.generation,'jobs':[],'datasets':self.dataset_catalog,
            'teleoperation':{'active':controlled,'hardware_open':controlled,'input_mode':self.input_mode},
            'manual':fixture_manual(self.input_mode),
            'recording':{'active':recording,'state':'recording' if recording else 'ready' if finished else 'idle',
                'dataset_id':receipt['dataset_id'] if recording or finished else None,
                'session_id':'fixture-native' if recording or finished else None,'episode_id':receipt['episode_id'] if recording else None,
                'last_episode':receipt if finished else None,'frames_written':42 if recording or finished else 0},
            'preview':{'active':True,'cameras':{role:{'connected':True,'last_frame_age_ms':15,'stream':{'capture_frames':10}} for role in ('top','wrist')}},
            'resources':{'device_inventory':{role:{'present':True} for role in ('leader','follower','top','wrist')}}}

    async def request(self,service,path,body=None,method=None,headers=None):
        self.calls.append({'service':service,'path':path,'body':body})
        if service=='studio': return self.studio_request(path,body,headers or {})
        return self.explorer_request(path,body)

    def explorer_request(self,path,body=None):
        if path=='/api/lab/motion-policy':
            if self.motion_policy_unavailable:raise OSError('Nonphysical native policy unavailable')
            return fixture_motion_policy(self.motion_states)
        if path=='/api/health': return {'armed':bool(self.mobile['robot']) and self.controlled,'session':{'thread_active':bool(self.mobile['robot']) and self.controlled},'jobs':[],'compute_job':None}
        if path=='/api/lab/rosmaster/status':return self.mobile_status('rosmaster')
        if path=='/api/lab/status':return self.mobile_status('tank')
        if path.startswith('/api/lab/lidar/'):return fixture_lidar(path.rsplit('/',1)[-1],self.lidar_state)
        if path=='/api/lab/record/start':
            self.mobile_start('tank',body['owner'],body);return self.mobile_status('tank')
        if path=='/api/lab/record/finish':
            self.mobile_finish(body['outcome']);return self.mobile_status('tank')
        if path.startswith('/api/status') or path=='/api/lab/capabilities':
            return {'profiles':{'tank_dock':{'robot':'tank'},'rosmaster_pick_place':{'robot':'rosmaster'}},'episodes':self.archives,'collections':self.collections,'jobs':[]}
        if path=='/api/fleet/captures':return {'active':None,'records':[]}
        if path.startswith('/api/fleet'): return {'robots':{},'active':False}
        if path=='/api/lab/recordings':return {'episodes':self.archives,'collections':self.collections}
        if path=='/api/lab/collections/prepare':return self.prepare_collection(body)
        if path.startswith('/api/lab/quality/'):return self.mobile_quality(path,body)
        if path.startswith('/api/lab/rosmaster/operations/'):
            identifier=path.rsplit('/',1)[-1];return self.operations.get(identifier,{'status':'pending','operation_id':identifier})
        return {}

    def prepare_collection(self,body):
        robot='tank' if body['profile'].startswith('tank') else 'rosmaster'
        value={'id':'fixture-series-'+robot,'profile':body['profile'],'layout':'fixture-scene','source':'synthetic_test','test_only':True}
        self.collections[value['id']]=value
        return value

    def mobile_status(self,robot):
        matches=self.mobile['robot']==robot
        recording={**self.mobile,'phase':self.mobile['phase'] if matches else 'idle','thread_active':matches and self.recording,'frames':42 if matches and self.mobile['episode_id'] else 0}
        if robot=='rosmaster':
            recording['episode']=recording['episode_id']
            return {'generation':self.generation,'armed':matches and self.controlled,'owner':self.owner if matches else None,'recording':recording}
        return {**recording,'generation':self.generation,'owner':self.owner if matches else None,'thread_active':matches and self.controlled,
                'recording':matches and self.recording,'error':None}

    def mobile_start(self,robot,owner,body):
        recording=body.get('record',body.get('action')=='record_start')
        if robot=='tank' and recording and self.controlled:self.generation+=1
        self.mobile_sequence+=1
        identifier='fixture-'+robot+'-'+str(self.mobile_sequence)
        self.mobile={'robot':robot,'phase':'recording' if recording else 'teleoperating','session_id':identifier,
            'episode_id':identifier+'-episode' if recording else None,'last_episode_id':self.mobile['last_episode_id'],
            'native_owner':owner,'collection_id':body.get('collection_id',body.get('collection')),'profile':body.get('profile')}
        self.owner=owner;self.controlled=True;self.recording=recording;self.finished=False

    def mobile_finish(self,outcome,interrupted=False):
        if self.recording and self.mobile['episode_id']:
            receipt={'id':self.mobile['episode_id'],'session':self.mobile['collection_id'],'robot':self.mobile['robot'],
                'native_owner':self.mobile['native_owner'],'status':'interrupted' if interrupted else 'complete','frames':42,
                'outcome':outcome,'profile':self.mobile['profile'],'category':'demonstration','source':'synthetic_test','test_only':True}
            if not any(row['id']==receipt['id'] for row in self.archives):self.archives.append(receipt)
            self.mobile['last_episode_id']=receipt['id']
        self.recording=False;self.finished=True;self.controlled=False;self.mobile['phase']='idle'

    def mobile_quality(self,path,body):
        identifier=path.split('/')[4]
        receipt=next((row for row in self.archives if row['id']==identifier),None)
        if receipt is None:raise ValueError('Nonphysical native archive receipt not found')
        if path.endswith('/exclude'):
            if body['collection_id']!=receipt['session']:raise ValueError('Nonphysical collection identity mismatch')
            return {'excluded':True,'training_eligible':False,'scientific_admission':'not_assessed','source':'synthetic_test','test_only':True}
        passed=receipt['status']=='complete'
        return {'state':'complete','episode_id':identifier,'quality':{'status':'pass' if passed else 'fail',
                'problems':[] if passed else ['Nonphysical interrupted archive']},'source':'synthetic_test','test_only':True}

    def mobile_packet(self,robot,owner,packet):
        action=packet.get('action')
        if action=='enable':self.mobile_start(robot,owner,packet)
        if action=='record_start':self.mobile_start(robot,owner,packet)
        if action=='record_finish':self.mobile_finish(packet.get('outcome','aborted'))
        if action=='release_control' or packet.get('kind')=='clear':
            self.mobile_finish('aborted',interrupted=True);self.generation+=1
        if packet.get('homebrain_request'):
            identifier=packet['homebrain_request']
            self.operations[identifier]={'status':'accepted','operation_id':identifier,'native':self.mobile_status(robot),'source':'synthetic_test'}

    def studio_request(self,path,body,headers):
        if path.startswith('/api/status') or path=='/api/lab/status':return self.studio()
        if path=='/api/lab/manual/capabilities':return fixture_manual(self.input_mode)
        if path=='/api/lab/manual/input':return self.manual_input(body)
        if path=='/api/datasets':
            dataset={'dataset_id':'ds_'+'a'*16,**body,'cameras':['wrist'] if body['camera_mode']=='wrist_only' else ['top','wrist']}
            self.dataset_catalog.append(dataset);return dataset
        if path.startswith('/api/teleoperation/start'):
            from urllib.parse import parse_qs,urlsplit
            self.input_mode=parse_qs(urlsplit(path).query).get('input_mode',['leader'])[0]
            self.mobile['robot']=None;self.controlled=True;self.active_operation=headers.get('X-Homebrain-Operation');return {'active':True}
        if path=='/api/lab/lease':return {'active':{'operation_id':self.active_operation}}
        if path in ('/api/teleoperation/stop','/api/lab/lease/stop'):
            self.controlled=False;return {'stopped':True}
        if path=='/api/record/start':
            self.dataset_id=body['dataset_id']
            self.input_mode=body.get('input_mode',self.input_mode or 'leader');self.manual_sequence=-1
            self.recording=True;self.finished=False
            if hasattr(self,'project_start'):self.project_start()
            return {'session_id':'fixture-native'}
        if path=='/api/lab/record/finish':self.recording=False;self.finished=True;return {'saving':True}
        if path.startswith('/api/episodes/'):
            return [{'storage':'episodes','metadata':self.studio()['recording']['last_episode']}] if self.finished else []
        if path.endswith('/validate'):return {'id':'fixture-validation','state':'running'}
        if path=='/api/lab/jobs/fixture-validation':return {'id':'fixture-validation','state':'completed','source':'synthetic_test'}
        return {}


    def manual_input(self, body):
        if not self.controlled or self.input_mode!='manual' or body['expected_generation']!=self.generation:
            raise ValueError('Fixture manual controller is stopped, stale or in leader mode')
        if body['operation_id']!=self.active_operation or body['sequence']<=self.manual_sequence:
            raise ValueError('Fixture manual ownership or sequence changed')
        self.manual_sequence=body['sequence']
        moving=any(body['velocities'].values())
        accepted=not(self.require_neutral and moving)
        if not moving:self.require_neutral=False
        self.calls[-1].update(accepted=accepted)
        return {'accepted':accepted,'requires_neutral':self.require_neutral,'input_mode':'manual','physical':False}

    async def observed(self,service,path='/api/status'):
        try:return {'available':True,'data':await self.request(service,path)}
        except OSError:return {'available':False,'data':{},'error':'Nonphysical fixture disconnected'}

    async def frame(self,service,path):
        return self.jpeg,'image/jpeg'

    async def stop(self,robot):
        self.calls.append({'robot':robot,'path':'fixture-stop','body':{}})
        if self.mobile['robot']==robot:self.mobile_finish('aborted',interrupted=True)
        self.controlled=False;self.generation+=1
        return {'stopped':True,'physical':False}


def fixture_recording_datasets():
    """Native contract fiction in an outbound-network-denied, visibly marked harness."""
    return [{'dataset_id':'ds_'+'b'*16,'name':'FIXTURE ONLY existing wrist dataset','task':'FIXTURE ONLY retained task',
             'source':'hardware','camera_mode':'wrist_only','cameras':['wrist'],'episodes':3,'fixture':True}]


def fixture_lidar(robot,state):
    if state=='offline':raise OSError('Nonphysical fixture disconnected')
    names=('scan','scan_rear') if robot=='rosmaster' else ('scan',)
    scans=[{'stream':name,'frame_id':'fixture_laser','source':'synthetic_test','sequence':7,
            'age_s':.02 if state=='fresh' else 5,'fresh':state=='fresh','status':state,
            'nearest_m':.38 if robot=='tank' else .51,'ranges_m':[.38,1.,None,2.],
            'angle_min':0,'angle_increment':1.5,'beam_stride':1,'sample_count':4,'valid_count':3} for name in names]
    return {'version':'homebrain.lidar.v1','robot_id':robot,'read_only':True,'scans':scans,'freshness_limit_s':1}


def fixture_manual(mode=None):
    names=('shoulder_pan','shoulder_lift','elbow_flex','wrist_flex','wrist_roll','gripper')
    return {'input_modes':['manual','leader'],'input_mode':mode,'input_ttl_s':.25,
        'joints':[{'name':name,'label':name.replace('_',' ').title(),'min':0 if name=='gripper' else -175,
                   'max':100 if name=='gripper' else 175,'unit':'percent_calibrated_range' if name=='gripper' else 'degrees'} for name in names],
        'physical_qualification':'pending_mode_specific_attended_check','capability_source':'synthetic_test'}


class FixtureControls(Controls):
    def __init__(self,lab):
        super().__init__(lab)
        self.sockets=set();self.tasks=set()

    async def open(self,socket,session):
        task=asyncio.current_task();self.sockets.add(socket);self.tasks.add(task)
        try:await super().open(socket,session)
        finally:self.sockets.discard(socket);self.tasks.discard(task)

    async def shutdown(self):
        await asyncio.gather(*(socket.close() for socket in list(self.sockets)),return_exceptions=True)
        if self.tasks:await asyncio.wait_for(asyncio.gather(*list(self.tasks),return_exceptions=True),2)

    async def mobile(self,socket,session,entry):
        if not await self.motion_input(session,entry):return await self.stationary(socket,session,entry)
        entry['owner']='fixture-owner-'+session['session_id']
        if not self.lab.native.controlled:self.lab.native.owner=entry['owner']
        entry['native']=SimpleNamespace(send=lambda raw:self.packet(raw,session['robot_id'],entry['owner']),
            close=lambda:self.closed(session['robot_id'],entry['owner']))
        status=self.lab.native.mobile_status(session['robot_id'])
        entry['state']=({'session_profile':status['recording'].get('profile'),'enabled':status['armed'],'arm_mode':'cartesian'}
            if session['robot_id']=='rosmaster' else status)
        await socket.send_json({'kind':'native_status','data':entry['state'],'owner':entry['owner']})
        await self.browser(socket,session,entry)

    async def packet(self,raw,robot,owner):
        packet=json.loads(raw)
        self.lab.native.calls.append({'service':'explorer','path':'fixture-ws/'+robot,'body':packet,'transport':'nonphysical_websocket'})
        self.lab.native.mobile_packet(robot,owner,packet)

    async def closed(self,robot,owner):
        if self.lab.native.mobile['robot']==robot and self.lab.native.mobile['native_owner']==owner:
            self.lab.native.mobile_finish('aborted',interrupted=True)
