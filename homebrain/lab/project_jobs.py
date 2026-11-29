"""Reviewed project recipes retain owner eligibility, corpus identity and idempotency."""
import json
import time
import uuid
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from fastapi import HTTPException
from .contracts import ActionRequest
from .workload import inspect


class Submission(BaseModel):
    model_config = ConfigDict(extra='forbid')
    recipe_id: Literal['native-act-fit-v1','native-smolvla-fit-v1','visual-evidence-adaptation-v1']
    corpus_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    idempotency_key: str = Field(min_length=8, max_length=128)
    resume_run_id: str | None = Field(default=None,pattern=r'^(native-motor|visual-evidence)-[a-f0-9]{12}$')


def arguments(body):
    value={'recipe_id':body.recipe_id,'corpus_sha256':body.corpus_sha256}
    if body.resume_run_id:value['resume_run_id']=body.resume_run_id
    return value


def prior(lab, body):
    with lab.journal.db() as db:
        row = db.execute('SELECT * FROM operations WHERE request_key=?',(body.idempotency_key,)).fetchone()
    if row is None:
        return None
    recorded = json.loads(row['request'])['arguments']
    supplied=arguments(body)
    if {key:value for key,value in recorded.items() if key!='resume_checkpoint_sha256'} != supplied:
        raise HTTPException(409,'Reviewed job key was reused for a different corpus, recipe or resume run')
    return json.loads(row['result']) if row['result'] else lab.result(row['id'],'pending',0)


async def submit(lab, body):
    existing = prior(lab, body)
    if existing:
        return existing
    from .storage import require
    require(lab,'training')
    load = await inspect(lab)
    if load['profile'] != 'Idle' or not load['inference_permitted']:
        raise HTTPException(409,'Project jobs wait for native idle and the existing resource reservation')
    evidence = await lab.swarm.call('jobs')
    require_recipe(evidence,body)
    review = lab.journal.profile('reviewed-job') or {}
    if any(review.get(key)!=value for key,value in body.model_dump(exclude_none=True).items()) or review.get('expires',0)<time.time():
        raise HTTPException(409,'Open the current project job review before submitting')
    run=await resume_review(lab,body)
    if run and review.get('resume_checkpoint_sha256')!=run['checkpoint_sha256']:
        raise HTTPException(409,'The owned resume checkpoint changed after review; open a new review')
    session = await lab.swarm.call('snapshot', {'target':'station-setup'})
    lab.journal.save_session(session)
    request = ActionRequest(action='submit_job',project_id='smart-swarm',session_id=session['session_id'],
        target_id=session['task_id'],expected_revision=session['revision'],idempotency_key=body.idempotency_key,
        arguments={**arguments(body),**({'resume_checkpoint_sha256':run['checkpoint_sha256']} if run else {})})
    return await lab.action(request)


def require_recipe(evidence,body):
    allowed={row['id'] for row in evidence.get('recipes',[])}
    current=evidence.get('recipe_eligibility',{}).get(body.recipe_id,{})
    if not current and body.recipe_id in ('native-act-fit-v1','native-smolvla-fit-v1'):
        current={**evidence.get('eligibility',{}),'corpus_sha256':evidence.get('corpus_sha256')}
    if body.recipe_id not in allowed or current.get('eligible') is not True or current.get('corpus_sha256')!=body.corpus_sha256:
        raise HTTPException(409,current.get('reason') or 'Project recipe eligibility or its reviewed corpus changed; refresh the evidence')
    return current


def install(api, lab):
    install_run_routes(api,lab)
    @api.post('/api/lab/v1/project-jobs')
    async def submit_job(body: Submission):
        return await submit(lab, body)

    @api.post('/api/lab/v1/project-jobs/review')
    async def review_job(body: Submission):
        evidence = await lab.swarm.call('jobs')
        require_recipe(evidence,body)
        run=await resume_review(lab,body)
        session = await lab.swarm.call('snapshot', {'target':'station-setup'})
        lab.journal.save_session(session)
        review = {**body.model_dump(exclude_none=True), 'session_id':session['session_id'], 'expires':time.time()+900,
                  **({'resume_checkpoint_sha256':run['checkpoint_sha256']} if run else {})}
        lab.journal.profile('reviewed-job',review)
        return {'review':review,'session':session,'resume':run or None}


async def resume_review(lab,body):
    if not body.resume_run_id:return {}
    run=await run_call(lab,'job_status',body.resume_run_id)
    if not run.get('resumable') or run.get('recipe_id')!=body.recipe_id or run.get('corpus_sha256')!=body.corpus_sha256:
        raise HTTPException(409,run.get('resume_reason') or 'Resume requires the same owned terminal run, recipe and admitted corpus')
    if not re.fullmatch('[a-f0-9]{64}',str(run.get('checkpoint_sha256',''))):
        raise HTTPException(409,'The owned optimizer checkpoint identity is unavailable')
    return run


async def run_call(lab,method,identifier):
    if not re.fullmatch('(native-motor|visual-evidence)-[a-f0-9]{12}',identifier):
        raise HTTPException(404,'Unknown owned project run')
    try:return await lab.swarm.call(method,{'identifier':identifier})
    except (ValueError,KeyError,OSError) as error:raise HTTPException(409,str(error)) from error


def install_run_routes(api,lab):
    @api.get('/api/lab/v1/project-jobs/runs')
    async def runs():
        return await lab.swarm.call('job_runs')

    @api.get('/api/lab/v1/project-jobs/runs/{identifier}')
    async def run_status(identifier:str):
        return await run_call(lab,'job_status',identifier)

    @api.post('/api/lab/v1/project-jobs/runs/{identifier}/cancel')
    async def cancel_run(identifier:str):
        return await run_call(lab,'job_cancel',identifier)
