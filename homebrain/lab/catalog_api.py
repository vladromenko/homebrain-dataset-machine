"""Native catalogs are read on demand, outside the live camera/control poll."""
import re
import uuid
from fastapi import HTTPException
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import BaseModel, ConfigDict
from .contracts import SessionSnapshot


class Inspect(BaseModel):
    model_config = ConfigDict(extra='forbid')
    dataset_id: str
    episode_id: str


def install(api, lab):
    install_project_reads(api, lab)
    install_recording_datasets(api,lab)
    install_native_catalog(api,lab)
    @api.get('/api/lab/v1/project-media/{project}/{relative:path}')
    def media(project: str, relative: str):
        registration=lab.swarm.registration()
        if project!='smart-swarm' or not registration or not relative.startswith('docs/setup/'):
            raise HTTPException(404)
        root=Path(registration['repository_path']).resolve()
        path=(root/relative).resolve()
        if not path.is_relative_to(root/'docs/setup') or path.suffix not in ('.svg','.png','.jpg') or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    @api.get('/api/lab/v1/datasets/{identifier}/episodes')
    async def episodes(identifier: str):
        if not re.fullmatch('ds_[a-f0-9]{16}',identifier):
            raise HTTPException(404)
        return await lab.native.request('studio','/api/episodes/'+identifier+'?include_frames=false')

    @api.post('/api/lab/v1/inspect')
    async def inspect(body: Inspect):
        if not re.fullmatch('ds_[a-f0-9]{16}',body.dataset_id) or not re.fullmatch('[A-Za-z0-9_-]{1,100}',body.episode_id):
            raise HTTPException(422,'Invalid native recording identity')
        records = await lab.native.request('studio',f'/api/episodes/{body.dataset_id}?include_frames=false&episode_id={body.episode_id}')
        if len(records) != 1:
            raise HTTPException(404,'Native episode receipt unavailable')
        task='so101-technical-hardware-check' if records[0].get('metadata',{}).get('recording_protocol')=='technical_hardware_check' else 'so101-placement'
        snapshot = SessionSnapshot(session_id=uuid.uuid4().hex,project_id='demonstrations',task_id=task,
            robot_id='so101',domain='physical',state='needs_review',instruction='Inspect the selected native recording receipt. No control was enabled.',
            native_ids={'dataset_id':body.dataset_id,'episode_id':body.episode_id},
            receipts=[{'source':'Studio native receipt','native_episode':records[0]}],
            project_state={'archive_inspection':True},permitted_actions=[]).model_dump()
        lab.journal.save_session(snapshot)
        lab.remember_selection(snapshot)
        return snapshot


def install_native_catalog(api, lab):
    from .episode_playback import install as install_playback
    from .studio_playback import install as install_studio_playback
    install_playback(api,lab)
    install_studio_playback(api,lab)
    @api.get('/api/lab/v1/catalog')
    async def catalog():
        studio = await lab.native.request('studio', '/api/status?catalog=1')
        explorer = await lab.native.request('explorer', '/api/status?catalog=1')
        return {'studio':studio,'explorer':explorer}


def install_recording_datasets(api, lab):
    @api.get('/api/lab/v1/so101/datasets')
    async def recording_datasets():
        from ..native_adapters.studio_datasets import catalog
        return {'datasets':await catalog(lab.native),
                'default_dataset_id':(lab.journal.profile('so101-demonstrations') or {}).get('dataset_id')}


def install_project_reads(api, lab):
    @api.get('/api/lab/v1/task-card')
    async def task_card(project_id: str, task_id: str):
        if project_id == 'smart-swarm':
            return await lab.swarm.call('task_card', {'target':task_id})
        from .catalog import tasks
        cards = [card for card in tasks() if card['task_id']==task_id]
        if project_id!='demonstrations' or not cards:
            raise HTTPException(404,'Task card unavailable')
        return cards[0]

    @api.get('/api/lab/v1/progress')
    async def progress(project_id: str):
        if project_id == 'smart-swarm':
            return await lab.swarm.call('progress')
        from .progress import demonstrations
        return demonstrations(lab.journal)

    @api.get('/api/lab/v1/project-jobs')
    async def jobs():
        return {**(await lab.swarm.call('jobs')), 'operations':lab.journal.jobs()}
