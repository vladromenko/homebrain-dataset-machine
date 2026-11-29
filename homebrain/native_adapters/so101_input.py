"""Browser input carries a short server-issued window into the native Studio owner."""
import secrets
import time
from ..lab.fencing import input_epoch, expected
from ..lab.project_control_scope import mode_bound


def window(entry):
    now = time.monotonic()
    windows = {key:stamp for key,stamp in entry.get('input_windows',{}).items() if 0 <= now-stamp <= .25}
    value = secrets.token_hex(12)
    entry['input_windows'] = {**windows, value:now}
    return value


async def capabilities(lab, session):
    if session['robot_id'] != 'so101':
        return None
    return await lab.native.request('studio','/api/lab/manual/capabilities')


async def input_packet(controls, session, entry, packet):
    input_epoch(packet,entry)
    if not entry.get('owned') or time.monotonic()-entry['last_packet'] > .7:
        raise PermissionError('Explicitly start focused SO101 manual control before joint input.')
    issued = entry.get('input_windows',{}).get(packet.get('input_window'))
    if issued is None or not 0 <= time.monotonic()-issued <= .25:
        raise PermissionError('Manual input expired in transit. Release and explicitly press the control again.')
    generation = expected(packet,entry.get('native_generation'))
    operation = entry.get('operation_id')
    if not operation or entry.get('input_mode') != 'manual':
        raise PermissionError('This browser does not own native manual mode.')
    sequence = packet.get('sequence')
    if type(sequence) is not int or sequence <= entry.get('browser_sequence',-1):
        raise PermissionError('Stale browser manual sequence.')
    native_sequence = entry.get('manual_sequence',-1)+1
    result = await controls.lab.native.request('studio','/api/lab/manual/input',{
        'operation_id':operation,'expected_generation':generation,'issued_monotonic':issued,
        'sequence':native_sequence,**{key:packet[key] for key in ('velocities','precision')}})
    entry.update(browser_sequence=sequence,manual_sequence=native_sequence)
    return result


async def neutral(controls, entry):
    if not entry.get('owned') or entry.get('input_mode') != 'manual':
        return
    entry['manual_sequence'] = entry.get('manual_sequence',-1)+1
    await controls.lab.native.request('studio','/api/lab/manual/input',{
        'operation_id':entry['operation_id'],'expected_generation':entry['native_generation'],
        'issued_monotonic':time.monotonic(),'sequence':entry['manual_sequence'],'velocities':{},'precision':True})


def bind(entry, mode, operation, generation):
    if mode not in ('manual','leader'):
        raise ValueError('Choose manual or leader SO101 input mode.')
    entry.update(input_mode=mode,operation_id=operation,native_generation=generation)
    entry.setdefault('manual_sequence',-1)
    entry.setdefault('browser_sequence',-1)


def mode(arguments, session):
    value = arguments.get('input_mode',session.get('project_state',{}).get('input_mode','leader'))
    if value not in ('manual','leader'):
        raise ValueError('Choose manual or leader SO101 input mode.')
    state = session.get('project_state',{})
    if mode_bound(session) and value != state.get('input_mode'):
        raise PermissionError('The prepared attempt is bound to '+state['input_mode']+' mode. Use its selected input mode.')
    session['project_state']['input_mode'] = value
    return value
