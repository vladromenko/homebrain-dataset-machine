"""Viewed information is independent of retained recording and native motor authority."""
import time


def cached(store):
    value = getattr(store,'state',lambda *args:None)('view_context')
    return value if value and time.time()-value.get('observed_unix_s',0)<15 else None


def information(session, view):
    if view is None:return session or {}
    return {key:view.get(key) for key in ('robot_id','project_id','task_id','camera_role','domain','route')}


def devices(runtime, info):
    if info.get('domain')=='simulation':return [robot_device(info)] if info.get('robot_id') else []
    result = [info['robot_id']] if info.get('robot_id') else []
    if info.get('camera_role'):result.append(info['robot_id']+'/'+info['camera_role'])
    if info.get('robot_id')=='so101' and info.get('camera_role')=='top' and runtime.config.get('camera_id'):
        result.append(runtime.config['camera_id'])
    return result


def robot_device(info):
    robot = info.get('robot_id')
    return 'simulation/'+robot if robot and info.get('domain')=='simulation' else robot


async def for_question(runtime, text, view):
    from .quick_answers import intent
    kind,robot = intent(text)
    if kind!='scene':return view
    if view and view.get('domain')!='physical':
        raise ValueError('The viewed namespace is simulation. A physical camera cannot represent that simulated view. Open the physical robot camera to inspect it.')
    if not robot and not view:raise ValueError('Choose a robot camera, or name SO101, Tank or ROSMASTER in the visual question.')
    if view and (not robot or robot==view['robot_id']):return view
    from ..lab.contracts import ViewContext
    from ..lab.view_context import resolve
    return await resolve(runtime.lab,ViewContext(robot_id=robot,camera_role='top' if robot=='so101' else 'front',route='Robots'))
