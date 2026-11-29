"""Informational view identity and bounded operator keyframes never grant a lease."""
import hashlib
import threading
import time
import uuid
from collections import OrderedDict
from .contracts import ViewContext

PAIRS = {'so101': ('top', 'wrist'), 'tank': ('front',), 'rosmaster': ('front',)}


class Frames:
    def __init__(self):
        self.lock = threading.Lock()
        self.frames = OrderedDict()

    def remember(self, robot, role, content, metadata):
        if len(content)>2_000_000:return None
        identifier = uuid.uuid4().hex
        entry = {'content':content,'robot_id':robot,'camera_role':role,'received_monotonic':time.monotonic(),
                 'received_unix_s':time.time(),'sha256':hashlib.sha256(content).hexdigest(),'metadata':dict(metadata)}
        with self.lock:
            self.frames[identifier] = entry
            if len(self.frames)>16:self.frames.popitem(last=False)
        return identifier

    def get(self, identifier, robot, role):
        with self.lock:entry = self.frames.get(identifier)
        if not entry:return None
        if entry['robot_id']!=robot or entry['camera_role']!=role:
            raise PermissionError('The frame reference belongs to another robot or camera. Refresh the displayed view.')
        elapsed = max(0,time.monotonic()-entry['received_monotonic'])
        return {**entry,'age_ms':entry['metadata']['age_ms']+elapsed*1000,'frame_ref':identifier}


def frames(lab):
    if not hasattr(lab,'operator_frames'):lab.operator_frames = Frames()
    return lab.operator_frames


async def task(lab, project, identifier, selection):
    selected = lab.journal.session(selection) if selection else {}
    if selected.get('project_id')==project and selected.get('task_id')==identifier:
        return {'task_id':identifier,'authority':'existing common session','domain':selected.get('domain','physical')}
    if project=='smart-swarm':
        value = await lab.swarm.call('task_card',{'target':identifier})
    else:
        from .catalog import tasks
        value = next((row for row in tasks() if row['task_id']==identifier),{})
    if value.get('task_id')!=identifier:raise ValueError('The viewed task is unavailable in this project.')
    return {'task_id':identifier,'authority':'project task card','domain':value.get('domain','physical')}


async def resolve(lab, body, selection=None):
    value = body.model_dump() if isinstance(body,ViewContext) else ViewContext.model_validate(body).model_dump()
    robot,role = value['robot_id'],value['camera_role']
    if role not in PAIRS[robot]:raise ValueError('Unsupported robot/camera pairing in the displayed view.')
    simulated = value['route']=='Simulation' or value['section']=='simulation'
    if simulated != (value['domain']=='simulation'):raise ValueError('Physical and simulation view namespaces must remain distinct.')
    if value['frame_ref'] and simulated:raise ValueError('A physical camera frame cannot identify a simulation view.')
    if value['task_id'] and not value['project_id']:raise ValueError('A viewed task requires its actual project.')
    if value['project_id']=='smart-swarm' and not lab.swarm.registration():raise ValueError('Smart Swarm is unavailable.')
    binding = await task(lab,value['project_id'],value['task_id'],selection) if value['task_id'] else None
    if binding and binding['domain']!=value['domain']:raise ValueError('The viewed task belongs to a different physical/simulation namespace.')
    image = frames(lab).get(value['frame_ref'],robot,role) if value['frame_ref'] else None
    evidence = {key:image[key] for key in ('frame_ref','sha256','age_ms','received_unix_s')} if image else None
    return {**value,'task_binding':binding,'frame':evidence,'frame_state':'fresh' if image and image['age_ms']<=500 else 'expired' if value['frame_ref'] else 'unknown',
            'observed_unix_s':time.time(),'authority':'informational view only; native control/recording ownership is separate'}


def install(app, runtime):
    from fastapi import HTTPException
    @app.post('/api/lab/v1/view-context')
    async def view_context(body: ViewContext):
        cursor = 'view_version:'+body.viewer_id if body.viewer_id else None
        if cursor:
            if runtime.store.state(cursor,-1)>body.view_version:return {'superseded':True}
            runtime.store.put(cursor,body.view_version)
        runtime.view_sequence = getattr(runtime,'view_sequence',0)+1
        sequence = runtime.view_sequence
        try:value = await resolve(runtime.lab,body)
        except (ValueError,PermissionError,KeyError) as error:raise HTTPException(409,str(error)) from error
        if runtime.view_sequence!=sequence or cursor and runtime.store.state(cursor)!=body.view_version:return {'superseded':True}
        runtime.store.put('view_context',value)
        return value
