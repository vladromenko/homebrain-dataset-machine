"""Exact visible action names bypass inference and use the same typed native boundary."""
import asyncio
import hashlib
import json
import re
from .intents import authorized
from ..lab.contracts import ActionRequest


async def execute(runtime, text, selection, view_context=None,intent_token=None):
    actions = authorized(text)
    if not actions:
        return None
    action = next(iter(actions))
    if action == 'stop':
        robots = stop_targets(text,cached_stop_session(runtime.lab,selection) if not view_context else None,view_context)
        results = await asyncio.gather(*(runtime.lab.emergency_stop(robot) for robot in robots),return_exceptions=True)
        missing = [robot for robot,result in zip(robots,results) if isinstance(result,Exception)]
        return {'message':'Native STOP requested for '+', '.join(robot.upper() for robot in robots)+'.'+(' Acknowledgement unavailable: '+', '.join(missing) if missing else ' Controller acknowledgements received.'),
                'physical_stop_confirmed':False}
    from .intent_fence import require
    session,fence=await require(runtime,intent_token,action,view_context)
    if action in ('enable_control','start_recording','finish_recording','prepare_session') and view_context and (view_context.get('domain')!='physical' or session and view_context['robot_id']!=session['robot_id']):
        raise PermissionError('You are viewing '+view_context['robot_id'].upper()+' in '+view_context['route']+
                              '. The retained recording has a different target or domain. Use the visible target’s controls to choose it explicitly.')
    if action == 'submit_job':
        from ..lab.project_jobs import Submission, submit
        review = runtime.lab.journal.profile('reviewed-job') or {}
        if not session or review.get('session_id') != session['session_id']:
            raise PermissionError('Review a project-approved job in Jobs before voice submission')
        result = await submit(runtime.lab,Submission(**{key:review[key] for key in ('recipe_id','corpus_sha256','idempotency_key')}))
    else:
        if session is None:
            raise ValueError('Select the task before this command')
        arguments = {'explicit_user_start':True} if action=='start_recording' else {}
        if action in ('enable_control','start_recording'):
            arguments['expected_native_generation'] = fence['native_stop_generation']
            arguments['expected_input_epoch'] = fence.get('input_epoch')
        key = hashlib.sha256(json.dumps([session['session_id'],session['revision'],action]).encode()).hexdigest()
        request = ActionRequest(action=action,project_id=session['project_id'],session_id=session['session_id'],
            target_id=session['task_id'],expected_revision=session['revision'],idempotency_key='utterance-'+key,
            arguments=arguments)
        result = await runtime.lab.action(request)
    runtime.store.audit('typed_operator_command', {'action':action,'result':result})
    return {'message':result['status'].capitalize()+': '+result['message'],'operation':result}


def stop_targets(text, session, view):
    words = ' '.join(re.findall(r'[a-z0-9]+',text.lower())).removeprefix('please ').removesuffix(' please')
    if words=='stop all':return ['so101','tank','rosmaster']
    named = next((robot for robot in ('so101','tank','rosmaster') if words=='stop '+robot),None)
    if named:return [named]
    if view:
        if view.get('domain')!='physical':raise PermissionError('Simulation is selected. Use its Stop control, or name a physical robot or say Stop all.')
        return [view['robot_id']]
    if session:return [session['robot_id']]
    raise PermissionError('Name SO101, Tank or ROSMASTER, or say Stop all, so the STOP target is explicit.')


def cached_stop_session(lab, selection):
    try:return lab.journal.session(selection) if selection else None
    except KeyError:return None
