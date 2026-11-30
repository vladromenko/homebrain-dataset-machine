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
from . import sim_assets,sim_runtime,sim_replay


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

    async def open(self, robot_id, identifier=None, simulation_kind=None, world_id=None, timeline_id=None):
        async with self.lock:
            current=self.status()
            if current['active']:
                sim=current.get('simulation') or {}
                if (current.get('robot_id'),current.get('capture_id'),sim.get('kind'),sim.get('world_id'),sim.get('timeline_id'))!=(robot_id,identifier,simulation_kind,world_id,timeline_id):
                    raise ValueError('Close the current RViz view before selecting another source')
                self.touch();return current
            from ..workload import inspect, yield_inference
            load=await inspect(self.lab)
            saved=sim_replay.manifest(Path(self.lab.config['native_data_root']),identifier) if identifier else None
            simulation_scope=bool(simulation_kind or saved)
            if simulation_scope and load['profile']!='Idle':raise ValueError('Simulation RViz yields to physical control, recording and native transitions. Retry when the station is idle.')
            if load['profile'] in ('Training','Native unavailable','Native transition'):
                detail=json.dumps(load['native_readback_errors']) if load['native_readback_errors'] else load['profile']
                raise ValueError('Native reservation is protected: '+detail+'. Retry RViz when the native station is ready.')
            await yield_inference(self.lab,native_transition=False)
            available=psutil.virtual_memory().available/2**30
            reserve=sim_runtime.reserve(self.lab.config,simulation_scope)
            budget=1.5 if simulation_kind else 1.
            if available < reserve+budget:
                raise ValueError(f'RViz needs {budget:g} GiB above its {reserve:g} GiB buffer; available {available:.2f} GiB. Close an unused viewer or wait, then Retry RViz.')
            await asyncio.to_thread(self.prepare,robot_id,identifier,simulation_kind,world_id,timeline_id)
            await asyncio.to_thread(process.start,'rviz',[sys.executable,'-m','homebrain.lab.rviz.session',str(self.folder/'request.json')],self.lab.config)
            self.touch();return self.status()

    def prepare(self, robot_id, identifier, simulation_kind=None, world_id=None, timeline_id=None):
        if simulation_kind and identifier:raise ValueError('Select one observation source')
        data=Path(self.lab.config['native_data_root']).resolve()
        saved=sim_replay.manifest(data,identifier) if identifier else None
        if robot_id not in (('so101','tank','rosmaster') if simulation_kind or saved else ('tank','rosmaster')):raise ValueError('No native SO101 ROS sensor producer is installed; use its shared Studio cameras')
        bag,topics=capture(data,identifier) if identifier else (None,[])
        request={'robot_id':robot_id,'capture_id':identifier,'bag':bag,'topics':topics,
            'data':str(data),'folder':str(self.folder),'session_id':uuid.uuid4().hex,
            'lock':json.loads((ASSETS/'lock.json').read_text())}
        if simulation_kind:
            request['native_sim_root']=sim_runtime.source(self.lab.config)
            request['simulation']=sim_assets.prepare(self.folder,simulation_kind,world_id,timeline_id,robot_id)
        if saved:request['simulation_replay']=sim_replay.prepare(self.folder,data,saved,robot_id)
        (self.folder/'request.json').write_text(json.dumps(request))
        self.write({'state':'starting','robot_id':robot_id,'capture_id':identifier,
            'domain':'SIM' if simulation_kind else 'REPLAY' if identifier else 'LIVE','ros_domain':74 if simulation_kind else 75 if identifier else 73,
            'simulation':request.get('simulation'),'simulation_replay':request.get('simulation_replay'),
            'use_sim_time':bool(identifier or simulation_kind),'opened_at':time.time(),'session_id':request['session_id']})

    def write(self, state):
        (self.folder/'status.json').write_text(json.dumps(state))

    async def close(self, reason='viewer_closed'):
        async with self.lock:
            await asyncio.to_thread(process.stop,self.lab.config,'rviz')
            self.write({**self.status(),'state':'closed' if not self.active() else 'closing','reason':reason})
            return self.status()

    async def observe(self, load):
        if self.active() and sim_runtime.must_yield(self.status(),load):
            await self.close('yielding_to_native_resources')
