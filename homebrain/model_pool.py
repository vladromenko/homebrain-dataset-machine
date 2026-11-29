"""One owned resident model; native control never waits for an inference response."""
import asyncio
import os
from pathlib import Path
import uuid
import psutil
from .process import identity,start,stop

POOLS = {}


def shared(config):
    runtime=Path(config.get('shared_model_runtime') or config['runtime']).resolve()
    if str(runtime) not in POOLS:POOLS[str(runtime)]=ModelPool({**config,'runtime':str(runtime)})
    return POOLS[str(runtime)]


def model_files(args):
    return [Path(args[index+1]) for index,value in enumerate(args[:-1]) if value in ('-m','--mmproj')]


def storage(args):
    files=[Path(args[0]),*model_files(args)]
    for path in files:
        if not path.is_file() or path.stat().st_size<=0:
            raise OSError('The existing model runtime or weights are unavailable: '+str(path))
        resolved=path.resolve()
        external=any(resolved.is_relative_to(root) for root in (Path('/mnt'),Path('/media'),Path('/run/media')))
        mounts=[Path(row.mountpoint) for row in psutil.disk_partitions(all=True) if row.mountpoint!='/']
        if external and not any(resolved.is_relative_to(mount) for mount in mounts):
            raise OSError('The expected model storage volume is not mounted: '+str(path))
    if not os.access(files[0],os.X_OK):raise OSError('The existing CPU model runtime is not executable')


def memory(config,args):
    available=psutil.virtual_memory().available/2**30
    footprint=sum(path.stat().st_size for path in model_files(args))/2**30
    required=config['min_available_gb']+max(config.get('model_start_headroom_gib',1.),footprint+.25)
    if available<required:
        raise PermissionError(f'Model admission needs {required:.2f} GiB available; measured {available:.2f} GiB. The native memory reservation remains protected.')


class ModelPool:
    def __init__(self,config):
        self.config=config
        self.switch=asyncio.Lock()
        self.vision_token=None
        self.guard=None

    def resident(self,name):
        return identity(Path(self.config['runtime'])/(name+'.json')) is not None

    async def allowed(self,modality):
        if not self.config.get('manage_models',True):raise PermissionError('Owned model management is disabled; native guidance remains available')
        if self.guard is None:raise PermissionError('The native workload guard is not connected yet')
        load=await self.guard()
        if not load.get('modalities',{}).get(modality,load.get('inference_permitted',False)):
            raise PermissionError('The '+modality+' model is yielding to the current native workload')

    async def begin_vision(self,configuration,args):
        operation=asyncio.create_task(self.switch_vision(configuration,args))
        try:return await asyncio.shield(operation)
        except asyncio.CancelledError:
            token=await operation
            await self.finish_vision(token)
            raise

    async def switch_vision(self,configuration,args):
        async with self.switch:
            if self.vision_token or self.resident('perception'):raise PermissionError('Another visual request owns the model pool')
            storage(args)
            token=uuid.uuid4().hex;self.vision_token=token
            try:
                await asyncio.to_thread(stop,self.config,'model')
                if self.resident('model'):raise PermissionError('The text model is still releasing the shared model pool')
                await self.allowed('vision')
                memory(self.config,args)
                await asyncio.to_thread(start,'perception',['nice','-n','15',*args],{**configuration,'runtime':self.config['runtime']})
                return token
            except BaseException:
                self.vision_token=None
                raise

    async def finish_vision(self,token):
        async with self.switch:
            if self.vision_token==token:
                await asyncio.to_thread(stop,self.config,'perception')
                self.vision_token=None

    async def text(self,configuration,args):
        async with self.switch:
            if self.vision_token or self.resident('perception') or self.resident('model'):return False
            storage(args)
            await self.allowed('text')
            memory(self.config,args)
            await asyncio.to_thread(start,'model',['nice','-n','15',*args],{**configuration,'runtime':self.config['runtime']})
            return True

    async def yield_all(self):
        async with self.switch:
            self.vision_token=None
            await asyncio.to_thread(stop,self.config,'perception')
            await asyncio.to_thread(stop,self.config,'model')
