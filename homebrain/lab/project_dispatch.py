"""Coordinate common resource/geometry checks without implementing scientific phases."""
from .fencing import project_request
from .project_effects import component,reviewed,bind,raw_leader_capture


async def dispatch(lab,operation,request):
    require_destination(lab,request.action)
    unresolved=[row for row in lab.journal.unresolved() if row['session_id']==request.session_id and row['id']!=operation]
    if unresolved and request.action not in ('reconcile','stop'):
        raise PermissionError('Reconcile the unresolved operation before another action')
    if request.action=='reconcile':
        from .recovery import reconcile_project
        return await reconcile_project(lab,operation,request)
    session=await lab.snapshot(request.session_id)
    if session['revision']!=request.expected_revision:
        raise ValueError('Project revision changed; refresh before acting')
    authority=session.get('project_state',{}).get('operator',{}).get('phase_authority')
    if request.action=='enable_control' and authority and authority.get('control_target')!=session['robot_id']:
        raise PermissionError('This is a fixed observation phase. Native control remains stopped.')
    geometry=lab.journal.profile('camera_geometry') or {}
    if request.action=='review_viewpoint':
        if not component(session):
            raise PermissionError('This project phase requires its station capture and confirmation workflow.')
        from .transitions import review_viewpoint
        receipt=await review_viewpoint(lab,session,request.arguments)
        return lab.result(operation,'accepted',request.expected_revision,'Current pilot framing reviewed; scientific qualification is unchanged.',receipt)
    if request.action in ('start_recording','start_mobile','mark','grant_relocation','predict','reveal'):
        raw_capture=request.action=='start_recording' and raw_leader_capture(session)
        if geometry.get('requires_recheck') and not (component(session) and reviewed(geometry)) and not raw_capture:
            raise PermissionError('Review current pilot framing or capture and confirm the required distributed station views.')
    if request.action in ('prepare_session','enable_control','start_recording','submit_job','start_mobile','predict'):
        from .workload import yield_inference
        await yield_inference(lab)
    bind(lab,operation,request,session)
    if request.action=='capture_station':
        if request.action not in lab.journal.session(request.session_id)['permitted_actions']:raise PermissionError('Station capture is unavailable in this project phase.')
        await lab.studio.setup_preview()
    if request.action=='start_recording':
        await lab.project_control(request,session)
    else:
        await lab.project_control(request)
    if request.action=='enable_control':
        return lab.result(operation,'accepted',request.expected_revision,'Native control transition acknowledged.')
    return await peer_action(lab,operation,request,session)


async def peer_action(lab, operation, request, session=None):
    outgoing=project_request(request)
    if request.action=='start_recording':
        session=session if session is not None else await lab.snapshot(request.session_id)
        outgoing['arguments']['input_mode']=session.get('project_state',{}).get('input_mode','leader')
    if request.action=='finish_recording':
        outgoing['_native_finish_binding']=lab.journal.profile('finalize:'+request.session_id)
    lab.journal.profile('peer-request:'+operation,outgoing)
    response=await lab.swarm.call('action',outgoing)
    response['native_acknowledgement']['project_operation_id']=response['operation_id']
    response['operation_id']=operation
    return response

def require_destination(lab, action):
    if action in ('start_recording','start_mobile','submit_job'):
        from .storage import require
        require(lab,'training' if action=='submit_job' else 'recording','so101' if action=='start_recording' else None)
