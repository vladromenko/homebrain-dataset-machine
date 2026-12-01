"""Project actions share the native control owner without changing scientific state."""
from .fencing import expected, input_epoch
from .project_control_scope import require_target
from ..native_adapters.so101_input import bind, mode


async def control(lab, request, session=None):
    if request.action not in ('enable_control','start_recording','finish_recording'):
        return
    session = session if session is not None else await lab.snapshot(request.session_id)
    require_target(session,request.action)
    if session['revision'] != request.expected_revision:
        raise ValueError('Project revision changed; refresh before acting')
    native = await lab.native.request('studio','/api/lab/status')
    if request.action == 'finish_recording' and native['recording'].get('active') is False:
        return saved_finish(lab,session,native)
    entry = lab.controls.require(session)
    input_epoch(request.arguments,entry)
    if request.action == 'enable_control':
        return await enable(lab,session,entry,native,request.arguments)
    dataset = session['native_ids'].get('studio_dataset_id') or session['readiness'].get('component',{}).get('native_dataset_id')
    if not dataset:
        raise ValueError('Prepare the project task before native recording')
    if request.action == 'start_recording':
        if not native['teleoperation'].get('active'):
            raise PermissionError('Explicitly enable native control before recording this project task.')
        mode(request.arguments,session)
        await lab.controls.record_permit(session,native,dataset,request.arguments)
        return
    finish(lab,session,native,dataset)


def saved_finish(lab, session, native):
    recording=native['recording']
    dataset=session['native_ids'].get('studio_dataset_id')
    episode=recording.get('last_episode') or {}
    starts=[row.get('native_acknowledgement',{}) for row in session['project_state'].get('homebrain_operations',[])
            if row.get('status')=='accepted']
    owned=any(row.get('active') is True and row.get('dataset_id')==dataset
              and row.get('session_id')==recording.get('session_id') for row in starts)
    if (not owned or recording.get('dataset_id')!=dataset or recording.get('hardware_open') is not False or recording.get('stop_errors')
            or recording.get('state')!='stopped' or episode.get('status')!='complete'
            or episode.get('dataset_id')!=dataset or episode.get('session_id')!=recording.get('session_id')
            or not recording.get('episode_id') or recording['episode_id']!=episode.get('episode_id')
            or not isinstance(episode.get('frames'),int) or episode['frames']<=0):
        raise PermissionError('The completed native save does not match this attempt and its accepted Start')
    lab.journal.profile('finalize:'+session['session_id'],{'dataset_id':dataset,
        'session_id':recording['session_id'],'episode_id':recording['episode_id'],'finish_intent':True})


async def enable(lab, session, entry, native, arguments):
    if native['teleoperation'].get('active') or native['recording'].get('active'):
        raise PermissionError('Native control or recording is already active. Reconcile its owner first.')
    if session['project_state'].get('operator',{}).get('task_kind') in ('component_pilot','motor_demonstration') and session['project_state'].get('input_mode_bound') is False:
        raise PermissionError('Prepare this pilot in its selected input mode before Start control.')
    generation = expected(arguments,native['hardware_stop_generation'])
    selected = mode(arguments,session)
    if session.get('project_state',{}).get('operator',{}).get('task_kind')=='technical_hardware_check' and selected!='manual':
        raise PermissionError('The attended technical hardware check permits manual input only')
    operation = lab.controls.permit(session,generation)
    bind(entry,selected,operation,generation)
    entry['owned'] = True
    result = await lab.studio.enable(generation,operation,selected)
    lab.journal.profile('input-mode:'+session['session_id'],{'input_mode':selected})
    return result


def finish(lab, session, native, dataset):
    if native['recording'].get('dataset_id')!=dataset or not native['recording'].get('session_id'):
        raise PermissionError('Native recording ownership changed; refresh the retained attempt before Finish')
    lab.controls.leases.finalize(session['session_id'])
    lab.journal.profile('finalize:'+session['session_id'],{'dataset_id':dataset,
        'session_id':native['recording']['session_id'],'episode_id':native['recording'].get('episode_id'),'finish_intent':True})
