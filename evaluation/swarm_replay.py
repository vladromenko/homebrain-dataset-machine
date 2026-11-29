"""Actual Smart Swarm facade over isolated replay. Outbound sockets are forbidden by browser_app."""
from pathlib import Path
import json
import shutil
import time
from types import MethodType
from unittest.mock import patch


class ReplaySwarm:
    def __init__(self,lab,root,source):
        from smart_swarm.lab_api import HomebrainProject
        from smart_swarm.episode import load
        self.lab,self.source=lab,Path(source)
        metadata=load(self.source/'dataset.json')
        if metadata.get('source')!='synthetic_test' or metadata.get('test_only') is not True:
            raise ValueError('Browser replay requires an existing explicitly technical native source')
        self.dataset='ds_'+'a'*16
        self.root=root;self.root.mkdir(parents=True)
        self.config={'data_root':root/'project','studio_project':root/'native','native_cpu_admission':True,
                     'studio_python':'fixture-not-executable','studio_origin':'http://127.0.0.1:8020'}
        self.destination=self.config['studio_project']/'data'/self.dataset
        (self.destination/'episodes').mkdir(parents=True)
        shutil.copyfile(self.source/'dataset.json',self.destination/'dataset.json')
        self.count=0;self.records=[];self.patches=[]
        self.studio_source=lab.native.studio;self.studio_boundary=lab.native.studio_request;self.manual_boundary=lab.native.manual_input
        lab.native.replay_started_ns=0;lab.native.replay_inputs=[]
        lab.native.studio=self.studio_status;lab.native.studio_request=self.studio_request;lab.native.manual_input=self.manual_input
        self.install()
        self.project=HomebrainProject(self.config)
        self.project.domain.perform=MethodType(perform,self.project.domain)
        self.lab.native.project_start=self.start

    def install(self):
        from .swarm_replay_status import snapshot,window,framing,technical_only,readiness
        values={'smart_swarm.studio.native_request':self.native,'smart_swarm.lab_pilot.native_request':self.native,
            'smart_swarm.lab_pilot_save.native_request':self.native,
            'smart_swarm.studio.native_status':lambda _:snapshot(self.lab.native),
            'smart_swarm.lab_pilot.native_binding':lambda *args,**kwargs:{'dataset_id':self.dataset},
            'smart_swarm.lab_pilot.pilot_readiness':lambda config,input_mode=None:readiness(self.lab.native,config,input_mode),
            'smart_swarm.attended_so101.verify_window':window,
            'smart_swarm.lab_station.capture_framing':lambda _:framing(self.lab.native),
            'smart_swarm.lab_station.optional_mobile':lambda _:{'available':False,'scope':'nonphysical replay'},
            'smart_swarm.studio.validate_story_episode':technical_only}
        for name,value in values.items():
            current=patch(name,value);current.start();self.patches.append(current)

    def studio_status(self):
        report=self.studio_source()
        if self.lab.native.recording:
            report['teleoperation'].update(active=False,hardware_open=False)
            report['recording'].update(hardware_open=True,settings={'input_mode':self.lab.native.input_mode})
        return report

    def studio_request(self,path,body,headers):
        result=self.studio_boundary(path,body,headers)
        if path.startswith('/api/teleoperation/start'):
            self.lab.native.manual_sequence=-1
            self.lab.native.replay_started_ns=time.monotonic_ns();self.lab.native.replay_inputs=[]
        if path=='/api/record/start':
            self.lab.native.active_operation=self.lab.controls.leases.dataset_operations.get(body['dataset_id'])
        return result

    def manual_input(self,body):
        result=self.manual_boundary(body)
        self.lab.native.replay_inputs.append({'time_ns':time.monotonic_ns(),'velocities':dict(body['velocities']),
                                            'recording':self.lab.native.recording})
        if self.lab.native.calls[-1]['path']=='/api/lab/manual/input':
            self.lab.native.calls[-1].update(accepted=result.get('accepted') is True,fixture_recording=self.lab.native.recording)
        return result

    def start(self):
        owner=self.lab.controls.leases.entries.get(self.lab.native.active_operation,{})
        project=any(row['session_id']==owner.get('session_id') and row['project_id']=='smart-swarm' for row in self.lab.journal.sessions())
        if not project:
            if hasattr(self.lab.native,'project_receipt'):
                del self.lab.native.project_receipt
            return
        from smart_swarm.episode import load, atomic
        self.count+=1
        source=sorted((self.source/'episodes').iterdir())[(self.count-1)%len(list((self.source/'episodes').iterdir()))]
        identifier=f'replay-attempt-{self.count}'
        target=self.destination/'episodes'/identifier
        shutil.copytree(source,target)
        metadata=load(target/'episode.json')
        if metadata.get('source')!='synthetic_test':
            raise ValueError('Browser replay episodes must remain explicitly synthetic')
        metadata.update(dataset_id=self.dataset,session_id='fixture-native',episode_id=identifier,
                        test_only=True,fixture_rebound_identity=True,fixture_rebound_input_mode=True,
                        input_mode=self.lab.native.input_mode)
        metadata['settings']={**metadata.get('settings',{}),'input_mode':self.lab.native.input_mode}
        metadata['provenance']={**metadata.get('provenance',{}),'input_mode':self.lab.native.input_mode}
        atomic(target/'episode.json',metadata)
        self.records.append({'id':identifier,'storage':'episodes','metadata':metadata})
        self.lab.native.project_receipt={'dataset_id':self.dataset,'session_id':'fixture-native','episode_id':identifier,
            'status':'complete','source':'synthetic_test','test_only':True}

    def native(self,config,path,body=None):
        self.lab.native.calls.append({'service':'studio','path':path,'body':body,'scope':'actual-facade-over-replay'})
        if path.startswith('/api/episodes/'):
            return list(self.records) if self.lab.native.finished else self.records[:-1]
        return self.lab.native.studio_request(path,body,{})

    def registration(self):
        return {'fixture':True,'repository_path':str(Path(__import__('smart_swarm.lab_api',fromlist=['__file__']).__file__).parents[2])}

    async def call(self,method,params=None):
        params=dict(params or {})
        params.pop('_native_finish_binding',None)
        return self.project.call({'method':method,'params':params})

    def close(self):
        self.project.close()
        self.lab.native.studio=self.studio_source;self.lab.native.studio_request=self.studio_boundary;self.lab.native.manual_input=self.manual_boundary
        for current in reversed(self.patches):
            current.stop()


def perform(domain,identifier,request):
    from smart_swarm.lab_actions import execute
    from smart_swarm.lab_cards import revision
    from smart_swarm.episode import atomic
    try:
        value=({'component':{'status':'TECHNICAL_REPLAY_ONLY'},'distributed':{'status':'unavailable'}}
               if request['action']=='readiness' else execute(domain.config,request))
        if request['action']=='readiness':
            atomic(domain.root/'last-readiness.json',value)
        result={'status':'accepted','native_acknowledgement':value,'reason':None,'receipts':[]}
    except Exception as error:
        result={'status':'rejected','native_acknowledgement':None,'reason':{'code':type(error).__name__,'message':str(error)},'receipts':[]}
    result.update(operation_id=identifier,resulting_revision=revision(domain.config,request['target_id']))
    domain.store.complete(identifier,result)
