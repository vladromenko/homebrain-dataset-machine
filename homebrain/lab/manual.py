"""Control-only sessions allocate no native dataset, collection or recording task."""
import uuid
from .contracts import SessionSnapshot
from .fencing import decorate, expected, input_epoch

PROFILES = {'so101':'so101_pick_place','tank':'tank_dock','rosmaster':'rosmaster_manual'}
TASKS = {'so101':'so101-placement','tank':'tank-docking','rosmaster':'rosmaster-placement'}


async def select(lab, robot):
    if robot not in PROFILES:
        raise ValueError('Unknown physical robot')
    snapshot = SessionSnapshot(session_id=uuid.uuid4().hex,project_id='manual-control',task_id='manual-'+robot,
        robot_id=robot,domain='physical',state='prepared',instruction='Press Start control. Recording is optional.',
        permitted_actions=['enable_control'],project_state={'control_only':True,'control_profile':PROFILES[robot]}).model_dump()
    lab.journal.save_session(snapshot)
    return await decorate(lab,snapshot)


async def enable(lab, session, arguments):
    from .motion_policy import require_motion
    require_motion(lab.config,session['robot_id'])
    from .transitions import state
    entry = lab.controls.require(session)
    input_epoch(arguments,entry)
    robot = session['robot_id']
    owner,path = ('studio','/api/lab/status') if robot=='so101' else ('explorer','/api/lab/status' if robot=='tank' else '/api/lab/rosmaster/status')
    observed = await lab.native.request(owner,path)
    generation = expected(arguments,observed['hardware_stop_generation' if robot=='so101' else 'generation'])
    if robot=='so101':
        if observed['teleoperation'].get('active') or observed['recording'].get('active'):
            raise PermissionError('A native SO101 controller or writer already owns this robot.')
        entry['owned'] = True
        operation = lab.controls.permit(session,generation)
        from ..native_adapters.so101_input import bind,mode
        selected = mode(arguments,session)
        bind(entry,selected,operation,generation)
        receipt = await lab.studio.enable(generation,operation,selected)
    elif robot=='tank':
        entry['owned'] = True
        receipt = await lab.native.request('explorer','/api/lab/record/start',{'owner':entry['owner'],
            'profile':PROFILES[robot],'scene':'Manual control without recording','record':False,'expected_generation':generation})
        session['native_ids']['native_session_id'] = receipt['session_id']
    else:
        receipt = await lab.controls.command(session,{'action':'enable','profile':PROFILES[robot],
            'observing':True,'expected_generation':generation})
    entry['owned'] = True
    state(session,'enabled','Manual control is active. Record starts a separate native attempt.',['prepare_recording'])
    return receipt


async def prepare_recording(lab, session, arguments):
    from .motion_policy import require_motion
    require_motion(lab.config,session['robot_id'])
    from .storage import require
    session['readiness']['storage'] = require(lab,'recording',session['robot_id'])
    from . import catalog
    from .transitions import state
    entry = lab.controls.require(session)
    input_epoch(arguments,entry)
    if not entry.get('owned'):
        raise PermissionError('Explicitly start this robot control before Record.')
    task = next(row for row in catalog.tasks() if row['task_id']==TASKS[session['robot_id']])
    if session['robot_id']=='so101':
        native = await lab.native.request('studio','/api/status?preparation=resources')
        expected(arguments,native['hardware_stop_generation'])
        lease = await lab.native.request('studio','/api/lab/lease')
        proof = lab.controls.leases.entries.get((lease.get('active') or {}).get('operation_id'),{})
        if not native['teleoperation'].get('active') or native['recording'].get('active') or proof.get('session_id')!=session['session_id']:
            raise PermissionError('Native SO101 control ownership changed before Record.')
        await lab.studio.check_preview(native,session.get('project_state',{}).get('input_mode','leader'))
        receipt = await lab.studio.bind_dataset(session,task,arguments)
    else:
        native = await lab.controls.observed(session)
        expected(arguments,native['generation'])
        if native.get('owner')!=entry.get('owner'):
            raise PermissionError('The active native controller belongs to another owner.')
        from ..native_adapters.collection import bind
        receipt = await bind(lab,session,task)
        if session['robot_id']=='rosmaster':
            await recording_handover(lab,session,task,arguments)
    session.update(project_id='demonstrations',task_id=task['task_id'])
    session['project_state']['control_only'] = False
    state(session,'enabled','Native recording task prepared. Record only the announced demonstration.',['start_recording'])
    lab.remember_selection(session)
    return receipt


async def recording_handover(lab, session, task, arguments):
    generation = arguments['expected_native_generation']
    stopped = await lab.controls.command(session,{'action':'release_control','expected_generation':generation})
    entry = lab.controls.require(session)
    input_epoch(arguments,entry)
    next_generation = generation+1
    enabled = await lab.controls.command(session,{'action':'enable','profile':task['control_profile'],
        'observing':True,'expected_generation':next_generation})
    session['project_state']['control_handover'] = {'from_generation':generation,'to_generation':next_generation,
        'native_stop':stopped,'native_enable':enabled,'source':'explicit Record handover; not an observed STOP refresh'}
