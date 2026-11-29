"""Project phase metadata narrows native authority; viewing a witness never grants it."""


def mode_bound(session):
    state=session.get('project_state',{})
    source=state.get('operator',{}).get('input_mode',{}).get('source')
    return bool(state.get('input_mode_bound') or source in ('prepared_attempt','native_recording_provenance','replacement_lineage'))


def require_target(session, action):
    if action not in ('enable_control', 'start_recording'):
        return
    operator = session.get('project_state', {}).get('operator')
    target = operator.get('phase_authority', {}).get('control_target') if operator else session['robot_id']
    if target != 'so101' or session['robot_id'] != 'so101':
        raise PermissionError('This project phase fixes the witness viewpoints and does not authorize native arm control. Follow its current phase instruction.')


async def readback(lab, session, native):
    active = bool(native.get('teleoperation',{}).get('active') or native.get('recording',{}).get('active'))
    owned = False
    if active and lab.controls:
        lease = await lab.native.request('studio','/api/lab/lease')
        operation = (lease.get('active') or {}).get('operation_id')
        owned = lab.controls.leases.entries.get(operation,{}).get('session_id')==session['session_id']
    session['readiness'].update(native_control_active=active,native_control_owned=owned)
