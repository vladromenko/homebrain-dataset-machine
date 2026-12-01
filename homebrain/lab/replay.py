"""Explicit optional derivation jobs; fixed native artifact identities only."""
import asyncio
import json
import re
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse
import psutil
import yaml
from ..config import ROOT


class Replay:
    def __init__(self, lab):
        self.lab = lab
        self.tasks = set()
        self.folder = Path(lab.config['runtime'])/'views'
        self.folder.mkdir(exist_ok=True)

    async def derive(self, identifier):
        if not re.fullmatch('[0-9a-f]{32}', identifier):
            raise ValueError('Invalid native capture identity')
        if self.tasks:
            raise ValueError('One optional replay derivation is already running')
        from .workload import inspect
        load = await inspect(self.lab)
        if load['profile'] != 'Idle' or not load['inference_permitted']:
            raise ValueError('Replay derivation waits for an idle native station and its existing memory reservation')
        record = self.lab.journal.profile('replay:'+identifier)
        if record and record['state'] in ('pending', 'ready'):
            return record
        catalog = await self.lab.native.request('explorer', '/api/fleet/captures')
        source = next((row for row in catalog['records'] if row['id'] == identifier), None)
        if not source or source['phase'] != 'complete':
            raise ValueError('Wait for the native MCAP capture to finish')
        if psutil.virtual_memory().available/2**30 < self.lab.config['min_available_gb']:
            raise ValueError('Replay derivation deferred by the existing memory reservation')
        native_root = Path(self.lab.config['native_data_root']).resolve()
        files = native_sources(native_root,identifier)
        record = {'id': identifier, 'state': 'pending', 'kind': 'derived_view', 'training_eligible': False}
        self.lab.journal.profile('replay:'+identifier, record)
        task = asyncio.create_task(self.run(identifier, files))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return record

    async def run(self, identifier, source):
        destination = self.folder/(identifier+'.rrd')
        process = None
        try:
            interpreter = self.lab.config['view_python']
            sources=[source] if isinstance(source,Path) else source
            process = await asyncio.create_subprocess_exec(interpreter, str(ROOT/'homebrain/lab/derive.py'),
                *map(str,sources), str(destination), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            stdout, stderr = await asyncio.wait_for(process.communicate(), 120)
            if process.returncode:
                raise ValueError(stderr.decode()[-1500:])
            result = {'id': identifier, 'state': 'ready', 'kind': 'derived_view', 'training_eligible': False,
                'provenance': json.loads(stdout), 'url': '/api/lab/v1/replays/'+identifier+'/view.rrd'}
        except Exception as error:
            result = {'id': identifier, 'state': 'failed', 'message': str(error), 'raw_retained': True}
        if process is not None and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 5)
            except TimeoutError:
                process.kill()
                await process.wait()
        self.lab.journal.profile('replay:'+identifier, result)


def native_sources(root,identifier):
    if not re.fullmatch('[0-9a-f]{32}',identifier):raise ValueError('Invalid native capture identity')
    folder=root/'fleet-captures'/identifier;bag=folder/'bag'
    paths=[root/'fleet-captures',folder,bag,folder/'manifest.json',bag/'metadata.yaml']
    if any(path.is_symlink() or not path.resolve().is_relative_to(root) for path in paths):
        raise ValueError('Invalid native MCAP capture path; raw artifacts retained')
    try:
        manifest=json.loads((folder/'manifest.json').read_text())
        if manifest.get('id')!=identifier or manifest.get('phase')!='complete':
            raise ValueError('Native MCAP manifest does not match this completed capture')
        info=yaml.safe_load((bag/'metadata.yaml').read_text())['rosbag2_bagfile_information']
        names=info['relative_file_paths']
        if (info.get('storage_identifier')!='mcap' or not isinstance(names,list) or not names
                or any(not isinstance(name,str) or not re.fullmatch(r'bag_(0|[1-9][0-9]*)\.mcap',name) for name in names)
                or len(set(names))!=len(names)):
            raise ValueError('Invalid finalized native MCAP chunk list')
        if {path.name for path in bag.iterdir()}!=set(names)|{'metadata.yaml'}:
            raise ValueError('Native MCAP bag contains missing or undeclared storage files')
        files=[bag/name for name in names]
        if any(path.is_symlink() or not path.is_file() or path.resolve().parent!=bag.resolve() for path in files):
            raise ValueError('Invalid native MCAP chunk path; raw artifacts retained')
        return sorted(files,key=lambda path:int(path.stem.removeprefix('bag_')))
    except (OSError,KeyError,TypeError,yaml.YAMLError) as error:
        raise ValueError('Finalized native MCAP metadata is unavailable; raw artifacts retained') from error


def install(api, lab):
    replay = Replay(lab)

    @api.get('/api/lab/v1/replays')
    async def catalog():
        native = await lab.native.request('explorer', '/api/fleet/captures')
        keys = ('id', 'phase', 'created_at', 'kind', 'domain', 'training_eligible', 'requested_seconds','recording_actor','quality')
        return {'captures': [{**{key: row.get(key) for key in keys},
            'simulation':{key:row.get('sim_observation_context',{}).get(key) for key in ('kind','world_id','timeline_id','robots')} if row.get('domain')=='SIM' else None} for row in native['records']]}

    @api.post('/api/lab/v1/replays/{identifier}')
    async def derive(identifier: str):
        try:
            return await replay.derive(identifier)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @api.get('/api/lab/v1/replays/{identifier}')
    def status(identifier: str):
        return lab.journal.profile('replay:'+identifier) or {'state': 'not_requested'}

    @api.get('/api/lab/v1/replays/{identifier}/view.rrd')
    def artifact(identifier: str):
        if not re.fullmatch('[0-9a-f]{32}', identifier):
            raise HTTPException(404)
        path = replay.folder/(identifier+'.rrd')
        if not path.is_file() or (lab.journal.profile('replay:'+identifier) or {}).get('state') != 'ready':
            raise HTTPException(404)
        return FileResponse(path, media_type='application/octet-stream')
