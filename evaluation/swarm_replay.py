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
        self.install()
        self.project=HomebrainProject(self.config)
        self.project.domain.perform=MethodType(perform,self.project.domain)
        self.lab.native.project_start=self.start

    def install(self):
        from .swarm_replay_status import snapshot,window,framing,technical_only
        values={'smart_swarm.studio.native_request':self.native,'smart_swarm.lab_pilot.native_request':self.native,
            'smart_swarm.lab_pilot_save.native_request':self.native,
            'smart_swarm.studio.native_status':lambda _:snapshot(self.lab.native),
            'smart_swarm.lab_pilot.native_binding':lambda *args,**kwargs:{'dataset_id':self.dataset},
            'smart_swarm.lab_pilot.pilot_readiness':lambda _:{'status':'READY_FOR_SO101_PILOT','technical_only':True},
            'smart_swarm.attended_so101.verify_window':window,
            'smart_swarm.lab_station.capture_framing':lambda _:framing(self.lab.native),
            'smart_swarm.lab_station.optional_mobile':lambda _:{'available':False,'scope':'nonphysical replay'},
            'smart_swarm.studio.validate_story_episode':technical_only}
        for name,value in values.items():
            current=patch(name,value);current.start();self.patches.append(current)

    def start(self):
        from smart_swarm.episode import load
        self.count+=1
        source=sorted((self.source/'episodes').iterdir())[(self.count-1)%len(list((self.source/'episodes').iterdir()))]
        identifier=f'replay-attempt-{self.count}'
        target=self.destination/'episodes'/identifier
        shutil.copytree(source,target)
        metadata=load(target/'episode.json')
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
