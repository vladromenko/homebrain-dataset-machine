"""Nonphysical native boundary for isolated browser route/state tests."""
import json
import asyncio
from types import SimpleNamespace
import cv2
import numpy as np
from homebrain.native_adapters.control import Controls


class FixtureNative:
    def __init__(self):
        self.calls=[];self.controlled=False;self.recording=False;self.finished=False;self.owner=None;self.active_operation=None;self.generation=7
        self.lidar_state='fresh'
        image=np.zeros((480,640,3),dtype=np.uint8)
        cv2.putText(image,'FIXTURE - NOT HARDWARE',(30,220),cv2.FONT_HERSHEY_SIMPLEX,.9,(150,240,180),2)
        self.jpeg=cv2.imencode('.jpg',image)[1].tobytes()

    def studio(self):
        receipt=getattr(self,'project_receipt',None) or {'dataset_id':'ds_'+'a'*16,'session_id':'fixture-native','episode_id':'fixture-episode',
                 'status':'complete','source':'synthetic_test','test_only':True}
        return {'hardware_stop_generation':self.generation,'jobs':[],
            'teleoperation':{'active':self.controlled,'hardware_open':self.controlled},
            'recording':{'active':self.recording,'state':'recording' if self.recording else 'ready' if self.finished else 'idle',
                'dataset_id':receipt['dataset_id'] if self.recording or self.finished else None,
                'session_id':'fixture-native' if self.recording or self.finished else None,'episode_id':receipt['episode_id'] if self.recording else None,
                'last_episode':receipt if self.finished else None,'frames_written':42 if self.recording or self.finished else 0},
            'preview':{'active':True,'cameras':{role:{'connected':True,'last_frame_age_ms':15,'stream':{'capture_frames':10}} for role in ('top','wrist')}},
            'resources':{'device_inventory':{role:{'present':True} for role in ('leader','follower','top','wrist')}}}

    async def request(self,service,path,body=None,method=None,headers=None):
        self.calls.append({'service':service,'path':path,'body':body})
        if service=='studio': return self.studio_request(path,body,headers or {})
        if path=='/api/health': return {'armed':self.controlled,'session':{'thread_active':self.controlled},'jobs':[],'compute_job':None}
        if path=='/api/lab/rosmaster/status': return {'generation':self.generation,'armed':self.controlled,'owner':self.owner,'recording':{'thread_active':self.recording}}
        if path=='/api/lab/status': return {'generation':7,'owner':self.owner,'thread_active':self.controlled,'recording':self.recording,'session_id':'fixture-native'}
        if path.startswith('/api/lab/lidar/'):return fixture_lidar(path.rsplit('/',1)[-1],self.lidar_state)
        if path=='/api/lab/record/start':
            self.controlled=True;self.recording=body['record'];self.owner=body['owner'];return {'session_id':'fixture-native'}
        if path in ('/api/status','/api/lab/capabilities'): return {'profiles':{'tank_dock':{'robot':'tank'},'rosmaster_pick_place':{'robot':'rosmaster'}}}
        if path.startswith('/api/fleet'): return {'robots':{},'active':False}
        if path=='/api/lab/recordings':return {'episodes':[],'collections':{}}
        if path=='/api/lab/collections/prepare':return {'id':'fixture-series','profile':body['profile'],'layout':'fixture-scene'}
        if path.startswith('/api/lab/rosmaster/operations/'):return {'status':'accepted','operation_id':path.rsplit('/',1)[-1]}
        return {}

    def studio_request(self,path,body,headers):
        if path.startswith('/api/status') or path=='/api/lab/status':return self.studio()
        if path=='/api/datasets':return {'dataset_id':'ds_'+'a'*16}
        if path.startswith('/api/teleoperation/start'):
            self.controlled=True;self.active_operation=headers.get('X-Homebrain-Operation');return {'active':True}
        if path=='/api/lab/lease':return {'active':{'operation_id':self.active_operation}}
        if path in ('/api/teleoperation/stop','/api/lab/lease/stop'):
            self.controlled=False;return {'stopped':True}
        if path=='/api/record/start':
            self.recording=True;self.finished=False
            if hasattr(self,'project_start'):self.project_start()
            return {'session_id':'fixture-native'}
        if path=='/api/lab/record/finish':self.recording=False;self.finished=True;return {'saving':True}
        if path.startswith('/api/episodes/'):
            return [{'storage':'episodes','metadata':self.studio()['recording']['last_episode']}] if self.finished else []
        if path.endswith('/validate'):return {'id':'fixture-validation','state':'running'}
        if path=='/api/lab/jobs/fixture-validation':return {'id':'fixture-validation','state':'completed','source':'synthetic_test'}
        return {}

    async def observed(self,service,path='/api/status'):
        try:return {'available':True,'data':await self.request(service,path)}
        except OSError:return {'available':False,'data':{},'error':'Nonphysical fixture disconnected'}

    async def frame(self,service,path):
        return self.jpeg,'image/jpeg'

    async def stop(self,robot):
        self.calls.append({'robot':robot,'path':'fixture-stop','body':{}})
        self.controlled=False;self.generation+=1
        return {'stopped':True,'physical':False}


def fixture_lidar(robot,state):
    if state=='offline':raise OSError('Nonphysical fixture disconnected')
    names=('scan','scan_rear') if robot=='rosmaster' else ('scan',)
    scans=[{'stream':name,'frame_id':'fixture_laser','source':'synthetic_test','sequence':7,
            'age_s':.02 if state=='fresh' else 5,'fresh':state=='fresh','status':state,
            'nearest_m':.38 if robot=='tank' else .51,'ranges_m':[.38,1.,None,2.],
            'angle_min':0,'angle_increment':1.5,'beam_stride':1,'sample_count':4,'valid_count':3} for name in names]
    return {'version':'homebrain.lidar.v1','robot_id':robot,'read_only':True,'scans':scans,'freshness_limit_s':1}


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
        entry['owner']='fixture-owner-'+session['session_id']
        self.lab.native.owner=entry['owner']
        entry['native']=SimpleNamespace(send=self.packet,close=self.closed)
        await self.browser(socket,session,entry)

    async def packet(self,raw):
        packet=json.loads(raw)
        if packet.get('kind')=='clear':self.lab.native.controlled=False
        if packet.get('action')=='release_control':self.lab.native.controlled=False;self.lab.native.generation+=1
        if packet.get('action')=='enable':self.lab.native.controlled=True
        if packet.get('action')=='record_start':self.lab.native.recording=True
        if packet.get('action')=='record_finish':self.lab.native.recording=False;self.lab.native.finished=True

    async def closed(self):
        self.lab.native.controlled=False
