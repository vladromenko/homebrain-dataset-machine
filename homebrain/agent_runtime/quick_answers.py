"""Exact status questions read native evidence without entering model inference."""
import re
import time
import asyncio
from .evidence import receipts, status


def intent(text):
    query = re.sub(r'[^\w\s]','',text.lower()).strip()
    if query in ('what next','whats next','what should i do next','what do i click','how do i enable control','что дальше','куда нажать','как включить управление'):
        return 'next',None
    if query in ('did it save','did this save','did this episode save','did the selected episode save','сохранилась ли запись','запись сохранилась'):
        return 'saved',None
    if query in ('why was this selected episode rejected','why was this episode rejected','why was the selected episode rejected','почему отклонили запись','почему эпизод отклонен'):
        return 'rejection',None
    scene = re.fullmatch(r'(?:what can|what does) (tank|rosmaster|so101|this robot|it) see(?: right now)?',query)
    if scene:return 'scene',scene[1] if scene[1] in ('tank','rosmaster','so101') else None
    if query in ('is this camera available','is the camera available'):return 'view',None
    view = re.fullmatch(r'is the camera available for (tank|rosmaster|so101)(?: right now)?',query)
    return ('view',view[1]) if view else (None,None)


async def execute(runtime, text, selection, view_context=None):
    kind,robot = intent(text)
    if kind in (None,'scene'):
        return None
    started = time.monotonic()
    needs_selection = kind!='view' and not (kind=='next' and view_context and not view_context.get('task_id'))
    session = await runtime.lab.snapshot(selection) if selection and needs_selection else None
    if kind=='next':
        message,evidence = await next_step(runtime.lab,session)
    elif kind=='saved':
        evidence = await receipts(runtime.lab,session)
        message = saved(session,evidence)
    elif kind=='rejection':
        response = await rejection(runtime,session)
        if response is None: return None
        message,evidence = response
    else:
        if view_context and view_context['domain']!='physical':
            return {'message':'Simulation is selected. Physical camera availability does not establish the simulated view; use its native simulation preview.',
                    'sources':[{'tool':'view namespace','result':view_context}]}
        robot = robot or (view_context or {}).get('robot_id')
        if not robot:raise ValueError('Choose a robot camera, or name the robot whose camera availability you want to check.')
        role = view_context.get('camera_role') if view_context and view_context['robot_id']==robot and view_context['domain']=='physical' else None
        message,evidence = await view(runtime.lab,robot,role)
    elapsed = time.monotonic()-started
    if view_context and session and view_context['robot_id']!=session['robot_id']:
        message = 'You are viewing '+view_context['robot_id'].upper()+'. The retained attempt belongs to '+session['robot_id'].upper()+'. '+message
    runtime.store.audit('native_assistant_readback',{'kind':kind,'selection':selection,'elapsed_s':elapsed,'evidence':evidence})
    return {'message':message,'sources':[{'tool':'native '+kind+' readback','result':evidence}],
            'performance':{'route':'native_readback','complete_answer_s':elapsed,'provider_metrics':[]}}


async def next_step(lab, session):
    if not session:
        return ('Open Robots → choose the robot → Control → Start control. For a dataset, choose a recording task in Projects.',{'selection':'none','authority':'configured UI procedure'})
    evidence = await status(lab,session)
    if session.get('project_state',{}).get('archive_inspection'):
        return 'You are inspecting an archived episode. Open Robots → choose a robot → Control → Start control, or select a new recording task in Projects.',evidence
    if session.get('blockers'):
        return 'Resolve: '+'; '.join(session['blockers']),evidence
    if session.get('project_id')=='demonstrations' and session['state'] in ('selected','prepared'):
        return f"Open Robots → {session['robot_id'].upper()} → Control and press Start control. Devices are checked automatically. Recording is optional.",evidence
    actions = session.get('permitted_actions',[])
    next_action = actions[0].replace('_',' ').capitalize() if actions else 'Wait for native readback' if session.get('pending_work') else 'Choose a new task or review the retained receipt'
    return session['instruction']+' Next: '+next_action+'.',evidence


def saved(session, evidence):
    rows = evidence.get('selected_receipts',[])
    if not rows:
        state = session['state'] if session else 'no task selected'
        return 'No saved native receipt is bound to this selection. Current state: '+state+'.'
    latest = rows[-1]
    receipt = latest['receipt']
    details = ['Native receipt retained', 'status: '+str(receipt.get('status','not reported'))]
    if latest.get('storage'): details.append('storage: '+str(latest['storage']))
    if receipt.get('frames') is not None: details.append(str(receipt['frames'])+' frames')
    if receipt.get('reason'): details.append('reason: '+str(receipt['reason']))
    return '; '.join(details)+'. Raw retention does not establish technical validation or scientific admission.'


async def view(lab, robot, role=None):
    from ..native_adapters.camera import frame
    try:
        content,kind,evidence = await asyncio.wait_for(frame(lab.native,robot,role or ('top' if robot=='so101' else 'front')),1)
        return f"{robot.upper()} {evidence['role']} view is available; frame age {evidence['age_ms']:.0f} ms. Open Robots → {robot.upper()} → Control for the current image.",evidence
    except TimeoutError:
        return 'Camera availability readback timed out; no fresh frame is verified. The preview keeps retrying independently.',{'robot_id':robot,'available':False,'reason':'readback_deadline','policy_input':False}
    except (OSError,ValueError,KeyError) as error:
        return str(error),{'robot_id':robot,'available':False,'reason':str(error),'policy_input':False}


async def rejection(runtime, session):
    evidence = await receipts(runtime.lab,session)
    rows = evidence.get('selected_receipts',[])
    reason = rows[-1]['receipt'].get('reason','') if rows else ''
    if not str(reason).startswith('operator_'):
        return None
    from .tools import episode
    evidence = await episode(runtime,session,runtime.adapters,'dataset')
    source = evidence.get('native_validation_source',{})
    message = 'The native receipt records an operator disposition: '+str(reason)+'. '+saved(session,evidence)
    message += ' The operator motivation and any historical technical failure are not established by this reason.'
    if source:
        message += f" Current procedure: {source['path']}:{source['start_line']}, revision {source['revision']}."
    return message+' Next: review the retained episode before choosing a new attempt.',evidence
