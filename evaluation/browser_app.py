"""Loopback-only fixture server. It has no native network transport or robot authority."""
import asyncio
import os
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from fastapi import FastAPI,Request
from fastapi.responses import HTMLResponse,Response
from fastapi.staticfiles import StaticFiles


def no_outbound_network(event,arguments):
    if event=='socket.connect':
        raise PermissionError('Nonphysical browser fixture cannot open any outbound connection')


sys.addaudithook(no_outbound_network)
from homebrain.config import ROOT
from homebrain.lab.api import router
from homebrain.lab.service import Lab
from homebrain.lab.catalog import descriptor
from homebrain.lab.contracts import SessionSnapshot
from homebrain.store import Store
from homebrain.memory_context import initialize
from homebrain.agent_runtime.runtime import Runtime
from homebrain.agent_runtime.api import install as install_assistant
from .browser_native import FixtureNative,FixtureControls

folder=Path(tempfile.mkdtemp(prefix='homebrain-browser-fixture-'))
os.environ['HOMEBRAIN_LAB_HANDOVER_DIR']=str(folder/'handover')
lab=Lab({'runtime':str(folder),'min_available_gb':8})
lab.native=FixtureNative();lab.studio.native=lab.native;lab.controls=FixtureControls(lab)
memory=Store(str(folder/'memory.sqlite'))
initialize(memory)
assistant=Runtime(lab.config,memory,lab,'fixture-token')
assistant.fixture_release=asyncio.Event()


async def fixture_investigation(*args):
    async with assistant.queue:
        yield {'type':'tool','tool':'NONPHYSICAL source fixture','state':'running'}
        await assistant.fixture_release.wait()
        yield {'type':'answer','text':'Nonphysical source investigation completed.'}
        yield {'type':'sources','sources':[{'tool':'read','result':{'path':'fixture-only.py','revision':'synthetic_test'}}]}


assistant.investigate=fixture_investigation


async def peer(method,params=None):
    if method=='descriptor':return {**descriptor(),'project_id':'smart-swarm','title':'Smart Swarm'}
    if method=='tasks':return {'tasks':[],'total':0}
    if method=='progress':return {'scope':'nonphysical fixture','attempts':0}
    if method=='jobs':return {'jobs':[],'eligibility':{'eligible':False},'recipes':[]}
    return {}


lab.swarm=SimpleNamespace(registration=lambda:{'fixture':True},call=peer,close=lambda:None)


@asynccontextmanager
async def lifespan(app):
    lab.fixture_recovery=asyncio.create_task(lab.recover())
    yield
    lab.fixture_recovery.cancel();await asyncio.gather(lab.fixture_recovery,return_exceptions=True)


app=FastAPI(lifespan=lifespan)


@app.get('/lab')
@app.get('/station')
def index():
    html=(ROOT/'homebrain/static/lab/index.html').read_text()
    return HTMLResponse(html.replace('<body>','<body><div style="background:#542;color:white;text-align:center">NONPHYSICAL BROWSER FIXTURE · NO ROBOT CONNECTION</div>'))


@app.get('/api/history')
@app.get('/api/events')
def empty():
    return []


@app.get('/fixture/calls')
def calls():
    return lab.native.calls


@app.get('/fixture/native-state')
def native_state():
    return {'controlled':lab.native.controlled,'recording':lab.native.recording,'physical':False}


@app.post('/fixture/manual-rearm')
def manual_rearm():
    lab.native.require_neutral=True
    return {'physical':False,'requires_neutral':True}


@app.post('/fixture/lidar/{state}')
def lidar_state(state:str):
    assert state in ('fresh','stale','offline')
    lab.native.lidar_state=state
    return {'physical':False}


@app.post('/fixture/reset')
async def reset():
    lab.fixture_recovery.cancel()
    workers=list(lab.workers)
    for worker in workers:worker.cancel()
    await asyncio.gather(lab.fixture_recovery,*workers,return_exceptions=True)
    await lab.controls.shutdown()
    await assistant.close();assistant.background=None;assistant.fixture_release=asyncio.Event()
    with lab.journal.db() as db:
        for table in ('sessions','operations','events','profiles'):db.execute('DELETE FROM '+table)
    if hasattr(lab.swarm,'project'):lab.swarm.close()
    lab.native=FixtureNative();lab.studio.native=lab.native;lab.controls=FixtureControls(lab)
    if os.environ.get('SMART_SWARM_REPLAY_SOURCE'):
        from .swarm_replay import ReplaySwarm
        lab.swarm=ReplaySwarm(lab,folder/('swarm-'+str(__import__('time').monotonic_ns())),os.environ['SMART_SWARM_REPLAY_SOURCE'])
    lab.locks.clear();lab.fixture_recovery=asyncio.create_task(lab.recover())
    with memory.db() as db:
        db.execute('DELETE FROM memory');db.execute('DELETE FROM memory_evidence');db.execute('DELETE FROM history')
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='assistant_investigations'").fetchone():db.execute('DELETE FROM assistant_investigations')
    return {'physical':False}


@app.post('/fixture/charging')
def charging():
    lab.native.motion_states={'tank':'charging','rosmaster':'charging'}
    return {'physical':False,'scope':'Outbound-network-denied browser fixture only'}


@app.post('/fixture/motion-policy/{robot}/{state}')
def motion_policy(robot:str,state:str):
    assert robot in ('tank','rosmaster') and state in ('charging','released','unavailable')
    lab.native.motion_policy_unavailable=state=='unavailable'
    if state!='unavailable':lab.native.motion_states[robot]=state
    return {'physical':False,'scope':'Outbound-network-denied browser fixture only'}


@app.get('/fixture/memories')
def fixture_memories():
    with memory.db() as db:
        rows=db.execute('SELECT m.*,e.device_id,e.project_id,e.dependencies FROM memory m LEFT JOIN memory_evidence e ON e.memory_id=m.id ORDER BY m.id DESC').fetchall()
    return [dict(row) for row in rows]


@app.post('/fixture/release-investigation')
def release_investigation():
    assistant.fixture_release.set()
    return {'physical':False}


@app.get('/api/lab/v1/frame/{robot}/{role}')
def frame(robot:str,role:str):
    from homebrain.lab.view_context import frames
    reference=frames(lab).remember(robot,role,lab.native.jpeg,{'age_ms':15,'sequence':10})
    return Response(lab.native.jpeg,media_type='image/jpeg',headers={'X-Frame-Age-Ms':'15','X-Frame-Sequence':'10','X-Frame-Ref':reference})


@app.post('/fixture/retained/{state}')
def retained(state:str,manual:bool=False):
    permitted=['reconcile'] if state in ('unknown','incomplete') else ['confirm_outcome','retry_validation']
    value=SessionSnapshot(session_id='fixture-control' if manual else 'fixture-retained',project_id='manual-control' if manual else 'demonstrations',task_id='manual-so101' if manual else 'so101-placement',
        robot_id='so101',domain='physical',state=state,instruction='Nonphysical retained attempt.',permitted_actions=permitted,
        receipts=[{'source':'synthetic_test','test_only':True}],native_ids={} if manual else {'dataset_id':'ds_'+'a'*16},project_state={'control_only':manual}).model_dump()
    lab.journal.save_session(value)
    return value


app.include_router(router(lab,'fixture-token'))
install_assistant(app,assistant,{})
app.mount('/lab-assets',StaticFiles(directory=ROOT/'homebrain/static/lab'),name='assets')


@app.get('/fixture/swarm-state')
def swarm_state():
    from smart_swarm.episode import sha
    from smart_swarm.lab_progress import progress
    from smart_swarm.lab_attempts import registry
    peer=lab.swarm
    return {'physical':False,'progress':progress(peer.config),'replacements':registry(peer.config),
            'raw_hashes':{str(path.relative_to(peer.destination)):sha(path)
                          for path in peer.destination.glob('episodes/*/frames.jsonl')}}


@app.post('/fixture/swarm-unknown')
def swarm_unknown():
    from smart_swarm.episode import atomic
    from smart_swarm.lab_pilot import pilot_path
    from smart_swarm.lab_cards import revision
    peer=lab.swarm;task='component-pilot-1'
    atomic(pilot_path(peer.config,task),{'task_id':task,'task_kind':'component_pilot','status':'placement_recording',
        'studio_dataset_id':peer.dataset,'preexisting_native_episode_ids':[]})
    peer.project.snapshot(task)
    request={'project_id':'smart-swarm','session_id':task,'target_id':task,'action':'start_recording',
        'arguments':{'explicit_user_start':True},'expected_revision':revision(peer.config,task),'idempotency_key':'fixture-lost-start'}
    peer.project.domain.store.reserve(request,request['expected_revision'])
    peer.project.domain.reconcile()
    return {'task_id':task,'physical':False}


@app.post('/fixture/swarm-relocation')
def swarm_relocation():
    from smart_swarm.episode import atomic
    from smart_swarm.lab_cards import all_cards
    peer=lab.swarm;card=all_cards(peer.config)[0]
    target=peer.config['data_root']/'physical-stories'/card['story_id']/'trial.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    atomic(target,{'card':card,'status':'recording','studio_dataset_id':peer.dataset,
        'markers':{'placement_closed':{'monotonic_ns':10,'assistance':'unknown','observed_placement_outcome':'unknown'}},
        'relocation_prompt_opened':{'monotonic_ns':20}})
    return {'task_id':card['story_id'],'physical':False}
