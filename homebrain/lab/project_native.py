"""Project actions share the native control owner without changing scientific state."""
from .fencing import expected, input_epoch
from .project_control_scope import require_target
from ..native_adapters.so101_input import bind, mode


async def control(lab, request):
    if request.action not in ('enable_control','start_recording','finish_recording'):
        return
    session = await lab.snapshot(request.session_id)
    require_target(session,request.action)
    if session['revision'] != request.expected_revision:
        raise ValueError('Project revision changed; refresh before acting')
    entry = lab.controls.require(session)
    input_epoch(request.arguments,entry)
    native = await lab.native.request('studio','/api/lab/status')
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


async def enable(lab, session, entry, native, arguments):
    if native['teleoperation'].get('active') or native['recording'].get('active'):
        raise PermissionError('Native control or recording is already active. Reconcile its owner first.')
    if session['project_state'].get('operator',{}).get('task_kind')=='component_pilot' and session['project_state'].get('input_mode_bound') is False:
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
