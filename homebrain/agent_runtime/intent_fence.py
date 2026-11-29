"""Capture operator intent before listening; a delayed utterance never inherits a newer STOP generation."""
import json
import time
import uuid
from pydantic import BaseModel,ConfigDict
from ..lab.contracts import ViewContext


class Intent(BaseModel):
    model_config=ConfigDict(extra='forbid')
    selection:str|None=None
    view_context:ViewContext|None=None
    observed:dict|None=None


def identity(view):
    return {key:(view or {}).get(key) for key in ('robot_id','domain','route','project_id','task_id')}


async def capture(runtime, selection, view=None, observed=None):
    session=await runtime.lab.snapshot(selection) if selection else None
    fence={key:session['readiness'].get(key) for key in ('native_stop_generation','input_epoch')} if session else {}
    stale=observed is not None and session and (observed.get('revision')!=session['revision'] or any(observed.get(key)!=value for key,value in fence.items()))
    token=uuid.uuid4().hex
    value={'selection':selection,'view':identity(view),'created':time.time(),'session':session,'fence':fence,'stale':bool(stale)}
    with runtime.store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS operator_intents(id TEXT PRIMARY KEY,data TEXT,created REAL)')
        db.execute('DELETE FROM operator_intents WHERE created<?',(time.time()-90,))
        db.execute('INSERT INTO operator_intents VALUES(?,?,?)',(token,json.dumps(value),value['created']))
    return token


async def require(runtime, token, action, view=None):
    if not token:raise PermissionError('This command has no current operator intent. Use its visible button or speak it again.')
    with runtime.store.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS operator_intents(id TEXT PRIMARY KEY,data TEXT,created REAL)')
        row=db.execute('SELECT data FROM operator_intents WHERE id=?',(token,)).fetchone()
    value=json.loads(row[0]) if row else None
    if not value or time.time()-value['created']>90:raise PermissionError('This command expired. Speak or send it again.')
    if value['stale']:raise PermissionError('Control state changed before this command. Refresh the workspace and speak or send it again.')
    if value['view']!=identity(view):raise PermissionError('The viewed target changed while this command was pending. Speak or send it again.')
    before=value['session']
    if not before:raise PermissionError('Open the robot control workspace or a recording attempt before this command.')
    current=await runtime.lab.snapshot(value['selection'])
    if current['revision']!=before['revision'] or any(current['readiness'].get(key)!=value['fence'].get(key) for key in value['fence']):
        raise PermissionError('STOP or control ownership changed while this command was pending. Speak or send it again.')
    if action not in before['permitted_actions']:raise PermissionError('This action is not currently available for the selected attempt. Follow its visible next step.')
    return before,value['fence']


def install(app,runtime):
    from fastapi import HTTPException
    from ..lab.view_context import resolve
    @app.post('/api/lab/v1/operator-intent')
    async def issue(body:Intent):
        try:
            view=await resolve(runtime.lab,body.view_context,body.selection) if body.view_context else None
            return {'intent_token':await capture(runtime,body.selection,view,body.observed)}
        except (ValueError,PermissionError,KeyError) as error:raise HTTPException(409,str(error)) from error
