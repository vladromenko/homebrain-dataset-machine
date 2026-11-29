"""Bound model context while retaining identities, reasons and source revisions."""
import asyncio


async def observed(native,owner,path='/api/status'):
    try:
        return await asyncio.wait_for(native.observed(owner,path),1.5)
    except TimeoutError:
        return {'available':False,'data':{},'error':'Current native readback timed out; retained receipts remain separate.'}


def compact(value, depth=0):
    if depth > 4:
        return '[deeper native evidence available on demand]'
    if isinstance(value, dict):
        return {key:compact(item,depth+1) for key,item in list(value.items())[:18]}
    if isinstance(value, list):
        return [compact(item,depth+1) for item in value[:3]]
    return value[:1000] if isinstance(value,str) else value


def selected(session):
    if not session:
        return {'selection':'No task selected'}
    keys = ('project_id','task_id','robot_id','state','instruction','permitted_actions','blockers')
    if session.get('project_state',{}).get('archive_inspection'):
        keys = tuple(key for key in keys if key!='task_id')
    return {**{key:session.get(key) for key in keys}, 'recording':recording(session.get('recording',{})),
            'receipt_count':len(session.get('receipts',[]))}


def recording(value):
    keys = ('state','phase','active','input_mode','hardware_open','episode_id','session_id','dataset_id','frames','error','writer_queue','writer_pending','hardware_stop_state','stop_errors')
    return {key:value[key] for key in keys if key in value}


async def status(lab, session):
    studio,explorer = await asyncio.gather(observed(lab.native,'studio'),observed(lab.native,'explorer','/api/health'))
    data = studio['data']
    preview = {name:{key:camera.get(key) for key in ('connected','error','last_frame_age_ms','observed_fps')}
               for name,camera in data.get('preview',{}).get('cameras',{}).items()}
    return {'selected':{key:session.get(key) for key in ('state','instruction','permitted_actions')} if session else None,'studio':{'recording':recording(data.get('recording',{})),
            'teleoperation':recording(data.get('teleoperation',{})),'preview':preview},
            'explorer':{key:explorer.get('data',{}).get(key) for key in ('armed','selected_robot','session','compute_job')},
            'availability':{'studio':{'available':studio['available'],'error':studio.get('error')},
                            'explorer':{'available':explorer['available'],'error':explorer.get('error')}},
            'authority':'Current native readback when available; operator-only'}


async def receipts(lab, session):
    if not session:
        return {'error':'No task selected'}
    result = []
    evidence = saved_sources(session)+await current_receipts(lab,session)
    candidates=[row for row in evidence if isinstance(row.get('native_episode'),dict)]
    expected=session['native_ids'].get('episode_id') or session['native_ids'].get('native_episode_id')
    for receipt in candidates[-4:]:
        value = receipt.get('native_episode')
        if not isinstance(value,dict):value={}
        metadata = value.get('metadata',value)
        keys = ('episode_id','session_id','task','status','source','test_only','frames','reason','error','abort_reason','stop_reason','termination','outcome','timing','quality','validation')
        selected_metadata = {key:compact(metadata[key]) for key in keys if key in metadata}
        identifier=metadata.get('episode_id',value.get('id'))
        if identifier and (not expected or identifier==expected):
            selected_metadata['episode_id']=identifier
            result.append({'source':receipt.get('source'),'storage':value.get('storage'),
                           'receipt':selected_metadata,'recording_evidence':True})
    result=list({row['receipt']['episode_id']:row for row in result}.values())
    configuration = {}
    dataset_id=session['native_ids'].get('dataset_id') or session['native_ids'].get('studio_dataset_id')
    if result and session['robot_id']=='so101' and dataset_id:
        catalog = await lab.native.request('studio','/api/status?catalog=selected-episode')
        dataset = next((row for row in catalog.get('datasets',[]) if row.get('dataset_id')==dataset_id),{})
        configuration.update({key:compact(dataset[key]) for key in ('source','camera_mode','cameras','settings','test_only') if key in dataset})
    return {'native_ids':session['native_ids'],'selected_receipts':result,'native_configuration':configuration,
            'other_receipts':compact([row for row in evidence if 'native_episode' not in row]),
            'scope':'Operator evidence, never policy input'}


async def current_receipts(lab, session):
    identifiers = session['native_ids']
    dataset=identifiers.get('dataset_id') or identifiers.get('studio_dataset_id')
    episode=identifiers.get('episode_id') or identifiers.get('native_episode_id')
    if session['robot_id']=='so101' and dataset and episode:
        records = await lab.native.request('studio',f"/api/episodes/{dataset}?include_frames=false&episode_id={episode}")
        if len(records)!=1:
            raise ValueError('Selected native receipt is unavailable; refresh the native archive')
        retained = [row for row in session['receipts'] if row.get('source')=='Studio validation']
        return retained+[{'source':'Studio current native receipt','native_episode':records[0]}]
    return session['receipts']


def recording_summary(row):
    receipt=row.get('receipt',{})
    return bool(row.get('recording_evidence') is True or receipt.get('episode_id')
                or row.get('storage') in ('episodes','quarantine','official LeRobot export'))


def saved_sources(session):
    state=session.get('project_state',{})
    operator=state.get('operator',{})
    raw=state.get('raw_save') or operator.get('capture_state',{}).get('studio') or {}
    result=[]
    if raw.get('episode_manifest') and isinstance(raw.get('recording'),dict) and raw['recording'].get('episode_id'):
        result.append({'source':'Project bound native raw save','native_episode':{
            **raw['recording'],'status':'saved_raw','storage':'episodes'}})
    export=state.get('native_export') or (operator.get('review') or {}).get('native_export') or {}
    identifiers=session.get('native_ids',{})
    episode=identifiers.get('episode_id') or identifiers.get('native_episode_id')
    if export.get('status')=='verified' and episode:
        result.extend({'source':'Verified native export','native_episode':{**row,'status':'export_verified','storage':'official LeRobot export'}}
                      for row in export.get('consumption',{}).get('episodes',[]) if row.get('episode_id')==episode)
    return result
