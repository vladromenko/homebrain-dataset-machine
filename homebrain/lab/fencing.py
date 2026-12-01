"""Bind delayed human actions to the STOP generation visible before admission."""
import httpx


async def decorate(lab, session):
    robot = session['robot_id']
    owner = 'studio' if robot == 'so101' else 'explorer'
    path = '/api/lab/rosmaster/status' if robot == 'rosmaster' else '/api/lab/status'
    try:
        observed = await lab.native.request(owner, path)
    except (OSError,ValueError,httpx.HTTPError) as error:
        session['readiness'].update(native_stop_generation=None,native_observation_available=False)
        session['blockers'].append('Native service unavailable: '+str(error)+'. Reconnect it and refresh; movement will not resume.')
        session['permitted_actions'] = [action for action in session['permitted_actions'] if action in ('stop','reconcile','next_task')]
        return session
    key = 'hardware_stop_generation' if robot == 'so101' else 'generation'
    session['readiness']['native_stop_generation'] = observed[key]
    entry = lab.controls.connections.get(session['session_id']) if lab.controls else None
    session['readiness']['input_epoch'] = entry.get('input_epoch') if entry else None
    if robot=='so101':
        session['readiness']['native_control_active'] = bool(observed.get('teleoperation',{}).get('active') or observed.get('recording',{}).get('active'))
        session['readiness']['input_mode'] = entry.get('input_mode') if entry else observed.get('teleoperation',{}).get('input_mode')
        session['readiness']['manual'] = observed.get('manual') or session['readiness'].get('manual')
    else:
        session['readiness']['native_control_active'] = bool(observed.get('armed') if robot=='rosmaster' else observed.get('thread_active'))
    return session


def expected(arguments, observed):
    generation = arguments.get('expected_native_generation')
    if type(generation) is not int or generation != observed:
        raise PermissionError('Native STOP generation changed. Refresh and explicitly enable control again.')
    return generation


def project_request(request):
    payload = request.model_dump() if hasattr(request, 'model_dump') else dict(request)
    payload['arguments'] = {key:value for key,value in payload.get('arguments', {}).items()
                            if key not in ('expected_native_generation','expected_input_epoch')}
    return payload


def input_epoch(arguments, entry):
    if 'expected_input_epoch' in arguments and arguments['expected_input_epoch'] != entry.get('input_epoch'):
        raise PermissionError('Control focus changed. Press Start control again explicitly.')
