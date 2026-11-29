"""Bounded optional visual interpretation, separate from all research-policy inputs."""
import time
import hashlib
from collections import deque
from types import SimpleNamespace
import cv2
import numpy as np
import httpx
from ..native_adapters.camera import frame


class Snapshot:
    def __init__(self, content, age):
        self.content = content
        self.frames = deque([(None,time.time()-age/1000)],maxlen=1)
        image = cv2.imdecode(np.frombuffer(content,np.uint8),cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError('Invalid native image')
        self.scene = SimpleNamespace(state={'quality':{'dark':float(image.mean())<45},
            'guidance':'Increase workspace lighting. I cannot reliably identify objects in this dark view.'})

    def status(self):
        return {'state':'Ready'}

    def jpeg(self):
        return self.content


async def observation(runtime, arguments, view=None):
    robot,role = arguments['robot_id'],arguments['role']
    if view and (view.get('domain')!='physical' or robot!=view['robot_id'] or role!=view['camera_role']):
        raise PermissionError('Visual tools are bound to the displayed robot/camera and cannot substitute a physical or different source.')
    from ..lab.view_context import frames
    cache = frames(runtime.lab)
    reference = view.get('frame_ref') if view else None
    entry = cache.get(reference,robot,role) if reference else None
    displayed = bool(entry and entry['age_ms']<=500)
    if displayed:
        content,metadata = entry['content'],{**entry['metadata'],'age_ms':entry['age_ms']}
    else:
        content,kind,metadata = await frame(runtime.lab.native,robot,role)
        reference = cache.remember(robot,role,content,metadata)
        entry = cache.get(reference,robot,role) if reference else None
    return content,{**metadata,'robot_id':robot,'role':role,'frame_ref':reference,
        'sha256':hashlib.sha256(content).hexdigest(),'captured_unix_s_estimate':time.time()-metadata['age_ms']/1000,
        'exposure_timestamp_verified':False,'displayed_frame_used':displayed,
        'source_note':'Displayed keyframe' if displayed else 'Fresh keyframe from the same authorized camera; displayed frame was absent or expired.'}


async def inspect(runtime, arguments, view_context=None):
    robot,role = arguments['robot_id'],arguments['role']
    try:
        content,metadata = await observation(runtime,arguments,view_context)
    except (OSError,ValueError,KeyError,httpx.HTTPError) as error:
        return {'robot_id':robot,'role':role,'available':False,'reason':str(error),'policy_input':False}
    from ..lab.workload import inspect as workload
    load = await workload(runtime.lab)
    if not load.get('modalities',{}).get('vision',load['profile']=='Idle') or load['available_gib'] < load['reservation_gib']+1:
        return {**metadata,'available':True,'deferred':True,'interpretation':'Visual inference deferred by native workload or memory reservation. The authorized source view remains available.','policy_input':False}
    snapshot = Snapshot(content,metadata['age_ms'])
    if snapshot.scene.state['quality']['dark']:
        return {**metadata,'available':True,'interpretation':snapshot.scene.state['guidance'],
                'uncertainty':'Insufficient lighting; no object or task-outcome claim.','policy_input':False,'metric_calibration':False}
    interpretation = await runtime.perception.describe(snapshot,str(arguments['question'])[:800])
    return {**metadata,'available':True,'interpretation':interpretation,'policy_input':False,'metric_calibration':False,
            'uncertainty':'Model interpretation of this timestamped keyframe; hidden objects, current scene changes and metric geometry are not established.'}
