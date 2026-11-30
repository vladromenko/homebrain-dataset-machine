"""Yield only Homebrain-owned inference processes to native workloads."""
import asyncio
import time
from pathlib import Path
import psutil
from .process import model_args
from .model_pool import shared


class Governor:
    def __init__(self, config, adapter, store):
        self.config,self.adapter,self.store = config,adapter,store
        self.state = "Monitoring"
        self.latest = None
        self.restart_after = 0
        self.pool=shared(config)
        self.pool.guard=self.workload

    async def workload(self):
        from .lab.workload import inspect
        return await inspect(self.lab)

    async def run(self):
        while True:
            try:
                await self.observe()
            except Exception as error:
                self.state = "Resource observation unavailable: "+type(error).__name__
            await asyncio.sleep(2)

    async def observe(self):
        load = await self.workload()
        self.store.put('resource_profile', load)
        available = load['available_gib']
        managed=self.config.get('manage_models',True)
        yielding = not load['inference_permitted'] or not managed
        self.state = load['profile']+' · '+load['qualification']
        disabled = (Path(self.config["runtime"])/"model-disabled").exists() or not managed
        process=self.pool.resident('model')
        perception=self.pool.resident('perception') or self.pool.vision_token is not None
        vision_permitted=managed and load.get('modalities',{}).get('vision',not yielding)
        if (yielding and process) or (not vision_permitted and perception):
            self.restart_after = time.monotonic()+30
            self.store.audit('inference_yield',load)
            await self.pool.yield_all()
            self.state = "Yielding to native recording, training or memory reservation"
        if not yielding and not disabled and not process and not perception and time.monotonic()>=self.restart_after and available>self.config["min_available_gb"]+self.config.get('model_start_headroom_gib',1.5):
            configuration={**self.config,'gpu_layers':0}
            args = model_args(configuration)
            if Path(args[0]).exists():
                if await self.pool.text(configuration,args):self.state = "Local CPU fallback available"
        if not managed:self.state=self.config.get('inference_unavailable_reason','Owned model management is disabled; native guidance remains available')
        viewer=getattr(getattr(self,'lab',None),'rviz',None)
        if viewer:await viewer.observe(load)
