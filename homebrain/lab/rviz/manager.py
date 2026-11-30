"""Use Homebrain's existing process identity, workload and memory admission."""
import asyncio
import json
import sys
import time
import uuid
from pathlib import Path
import psutil
from ... import process
from .assets import ASSETS, capture


class Manager:
    def __init__(self, lab):
        self.lab=lab;self.lock=asyncio.Lock()
        self.folder=Path(lab.config['runtime'])/'rviz';self.folder.mkdir(mode=0o700,exist_ok=True)

    def active(self):
        return process.identity(Path(self.lab.config['runtime'])/'rviz.json')

    def touch(self):
        if self.active():(self.folder/'heartbeat').touch()

    def status(self):
        try:state=json.loads((self.folder/'status.json').read_text())
        except (OSError,ValueError):state={'state':'closed'}
        active=self.active()
        if not active and state['state'] in ('starting','running'):state={**state,'state':'interrupted','message':'Owned RViz process exited; reopen explicitly'}
        return {**state,'active':bool(active),'url':'/lab/rviz/','scope':'observation_only',
            'native_reservation_gib':self.lab.config['min_available_gb']}

    async def open(self, robot_id, identifier=None):
        async with self.lock:
            current=self.status()
            if current['active']:
                if (current.get('robot_id'),current.get('capture_id'))!=(robot_id,identifier):
                    raise ValueError('Close the current RViz view before selecting another source')
                self.touch();return current
            from ..workload import inspect, yield_inference
            load=await inspect(self.lab)
            if load['profile'] in ('Training','Native unavailable','Native transition'):
                detail=json.dumps(load['native_readback_errors']) if load['native_readback_errors'] else load['profile']
                raise ValueError('Native reservation is protected: '+detail+'. Retry RViz when the native station is ready.')
            await yield_inference(self.lab,native_transition=False)
            available=psutil.virtual_memory().available/2**30
            if available < self.lab.config['min_available_gb']+1:
                raise ValueError(f'RViz needs 1 GiB above the native {self.lab.config["min_available_gb"]} GiB reserve; available {available:.2f} GiB. Close an unused viewer or wait, then Retry RViz.')
            await asyncio.to_thread(self.prepare,robot_id,identifier)
            await asyncio.to_thread(process.start,'rviz',[sys.executable,'-m','homebrain.lab.rviz.session',str(self.folder/'request.json')],self.lab.config)
            self.touch();return self.status()

    def prepare(self, robot_id, identifier):
        if robot_id not in ('tank','rosmaster'):raise ValueError('No native SO101 ROS sensor producer is installed; use its shared Studio cameras')
        data=Path(self.lab.config['native_data_root']).resolve()
        bag,topics=capture(data,identifier) if identifier else (None,[])
        request={'robot_id':robot_id,'capture_id':identifier,'bag':bag,'topics':topics,
            'data':str(data),'folder':str(self.folder),'session_id':uuid.uuid4().hex,
            'lock':json.loads((ASSETS/'lock.json').read_text())}
        (self.folder/'request.json').write_text(json.dumps(request))
        self.write({'state':'starting','robot_id':robot_id,'capture_id':identifier,
            'domain':'REPLAY' if identifier else 'LIVE','ros_domain':75 if identifier else 73,
            'use_sim_time':bool(identifier),'opened_at':time.time(),'session_id':request['session_id']})

    def write(self, state):
        (self.folder/'status.json').write_text(json.dumps(state))

    async def close(self, reason='viewer_closed'):
        async with self.lock:
            await asyncio.to_thread(process.stop,self.lab.config,'rviz')
            self.write({**self.status(),'state':'closed' if not self.active() else 'closing','reason':reason})
            return self.status()

    async def observe(self, load):
        if self.active() and (load['profile']=='Training' or load['available_gib']<load['reservation_gib']):
            await self.close('yielding_to_native_resources')
