"""Selected attempt notifications use bound native receipts, never global admission counters."""
import hashlib
import json


def emit(events,session,kind,message,evidence):
    signature=hashlib.sha256(json.dumps([session['session_id'],kind,evidence],sort_keys=True).encode()).hexdigest()
    return events.emit('attempt:'+signature,session['robot_id'].upper()+' · '+session['task_id']+': '+message,once=True)


def reconcile(events,session):
    binding,saved=bound_receipts(session)
    if saved:
        emit(events,session,'raw_saved','Raw recording retained. Technical validation and scientific admission are separate.',binding)
        technical=session.get('project_state',{}).get('technical_validation')
        if technical and technical.get('state') in ('completed','failed','cancelled','interrupted','stopped'):
            emit(events,session,'technical','Native validation job '+technical['state']+'. Review its exact report; completion alone does not establish scientific admission.',{**binding,'job':technical.get('id',technical.get('job_id')),'state':technical['state']})
    operator=session.get('project_state',{}).get('operator',{})
    review=operator.get('review')
    if isinstance(review,dict) and review:
        decision={key:review[key] for key in ('status','reason','outcome','decision','receipt_id') if key in review}
        emit(events,session,'project_review','Project review: '+str(review.get('status','reported'))+'. '+str(review.get('reason',''))+' Scientific history admission requires the project’s explicit history receipt.',{**binding,'task':session['task_id'],'review':decision})
    recording=session.get('recording',{})
    if (binding['dataset_id'] or binding['native_session_id']) and recording.get('state') in ('failed','error'):
        emit(events,session,'writer_failure','The bound native writer reports '+str(recording.get('error') or recording['state'])+'. Retain and reconcile this attempt.',{**binding,'error':recording.get('error')})
    state=session.get('state')
    if state in ('unknown','incomplete','needs_review'):
        emit(events,session,'review_required','Attempt '+state.replace('_',' ')+'. '+session.get('instruction','Review its retained native evidence before the next attempt.'),{**binding,'state':state,'reason':session.get('blockers',[])})


def bound_receipts(session):
    ids=session.get('native_ids',{})
    operator=session.get('project_state',{}).get('operator',{})
    episode=ids.get('episode_id') or operator.get('native_recording_id')
    binding={'episode_id':episode,'dataset_id':ids.get('dataset_id',ids.get('studio_dataset_id')),'native_session_id':ids.get('native_session_id')}
    saved=[]
    for row in session.get('receipts',[]):
        receipt=row.get('native_episode',{})
        metadata=receipt.get('metadata',receipt)
        identifier=metadata.get('episode_id',receipt.get('id'))
        same_dataset=not metadata.get('dataset_id') or metadata['dataset_id']==binding['dataset_id']
        same_session=not metadata.get('session_id') or metadata['session_id']==binding['native_session_id']
        if episode and identifier==episode and same_dataset and same_session:saved.append(metadata)
    return binding,saved


async def selected(lab,store,events):
    identifier=store.state('selected_session')
    if not identifier:return
    cursor=store.state('notification_cursor',0)
    rows=lab.journal.events(cursor)
    for row in rows:
        if row['kind']=='session' and row['session_id']==identifier:reconcile(events,row['payload'])
    if rows:store.put('notification_cursor',rows[-1]['sequence'])
    snapshot=await lab.snapshot(identifier)
    reconcile(events,snapshot)
