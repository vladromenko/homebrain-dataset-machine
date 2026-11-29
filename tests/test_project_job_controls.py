"""Reviewed resume and cancellation use mocked owned jobs; no worker or hardware starts."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab.journal import Journal
from homebrain.lab.project_jobs import install


@pytest.fixture
def setup(tmp_path,monkeypatch):
    corpus='a'*64;checkpoint='b'*64;identifier='native-motor-0123456789ab'
    run={'run_id':identifier,'recipe_id':'native-act-fit-v1','corpus_sha256':corpus,'resumable':True,
         'checkpoint_sha256':checkpoint,'status':'paused_at_requested_boundary'}
    async def peer(method,params=None):
        if method=='jobs':return {'recipes':[{'id':'native-act-fit-v1'}],'recipe_eligibility':{'native-act-fit-v1':{'eligible':True,'corpus_sha256':corpus}}}
        if method=='snapshot':return {'session_id':'station-setup','task_id':'station-setup','revision':1}
        if method=='job_status':return dict(run)
        if method=='job_runs':return {'runs':[dict(run)]}
        if method=='job_cancel':return {'run_id':params['identifier'],'status':'cancellation_requested'}
        raise AssertionError(method)
    journal=Journal(tmp_path/'lab.sqlite')
    async def action(request):
        operation,_=journal.intent(request)
        result={'operation_id':operation['id'],'status':'accepted','revision':1,'message':'Mock dispatch; no worker'}
        journal.complete(operation['id'],result);return result
    lab=SimpleNamespace(journal=journal,swarm=SimpleNamespace(call=AsyncMock(side_effect=peer)),action=AsyncMock(side_effect=action))
    monkeypatch.setattr('homebrain.lab.storage.require',lambda *args:{'verified':True})
    monkeypatch.setattr('homebrain.lab.project_jobs.inspect',AsyncMock(return_value={'profile':'Idle','inference_permitted':True}))
    api=FastAPI();install(api,lab)
    body={'recipe_id':'native-act-fit-v1','corpus_sha256':corpus,'idempotency_key':'reviewed-job-key','resume_run_id':identifier}
    return SimpleNamespace(client=TestClient(api),lab=lab,body=body,run=run)


def test_reviewed_resume_binds_owned_run_corpus_checkpoint_and_idempotent_retry(setup):
    f=setup;review=f.client.post('/api/lab/v1/project-jobs/review',json=f.body)
    assert review.status_code==200 and review.json()['review']['resume_checkpoint_sha256']==f.run['checkpoint_sha256']
    first=f.client.post('/api/lab/v1/project-jobs',json=f.body)
    assert first.status_code==200
    request=f.lab.action.call_args.args[0]
    assert request.arguments=={'recipe_id':f.body['recipe_id'],'corpus_sha256':f.body['corpus_sha256'],
        'resume_run_id':f.body['resume_run_id'],'resume_checkpoint_sha256':f.run['checkpoint_sha256']}
    f.run.update(resumable=False,status='running')
    assert f.client.post('/api/lab/v1/project-jobs',json=f.body).json()==first.json()
    assert f.lab.action.await_count==1
    assert f.client.post('/api/lab/v1/project-jobs',json={**f.body,'resume_run_id':'native-motor-abcdef012345'}).status_code==409


def test_changed_checkpoint_or_mismatched_recipe_cannot_resume(setup):
    f=setup;assert f.client.post('/api/lab/v1/project-jobs/review',json=f.body).status_code==200
    f.run['checkpoint_sha256']='c'*64
    assert f.client.post('/api/lab/v1/project-jobs',json=f.body).status_code==409
    f.run['recipe_id']='native-smolvla-fit-v1'
    assert f.client.post('/api/lab/v1/project-jobs/review',json=f.body).status_code==409
    f.lab.action.assert_not_awaited()


def test_resume_retains_native_idle_reservation_gate(setup,monkeypatch):
    f=setup;assert f.client.post('/api/lab/v1/project-jobs/review',json=f.body).status_code==200
    monkeypatch.setattr('homebrain.lab.project_jobs.inspect',AsyncMock(return_value={'profile':'Recording','inference_permitted':False}))
    result=f.client.post('/api/lab/v1/project-jobs',json=f.body)
    assert result.status_code==409 and 'native idle' in result.json()['detail']
    f.lab.action.assert_not_awaited()


def test_cancel_and_status_bypass_pending_action_queue_and_reject_foreign_ids(setup,monkeypatch):
    f=setup
    f.lab.action.side_effect=AssertionError('Pending actions must not block owned cancellation')
    monkeypatch.setattr('homebrain.lab.project_jobs.inspect',AsyncMock(side_effect=AssertionError('No resource admission is required to cancel')))
    assert f.client.get('/api/lab/v1/project-jobs/runs').json()['runs'][0]['run_id']==f.run['run_id']
    assert f.client.get('/api/lab/v1/project-jobs/runs/'+f.run['run_id']).status_code==200
    result=f.client.post('/api/lab/v1/project-jobs/runs/'+f.run['run_id']+'/cancel',json={})
    assert result.json()['status']=='cancellation_requested'
    f.lab.action.assert_not_awaited()
    assert f.client.post('/api/lab/v1/project-jobs/runs/unrelated/cancel',json={}).status_code==404
    assert f.client.post('/api/lab/v1/project-jobs/review',json={**f.body,'resume_run_id':'../foreign'}).status_code==422
