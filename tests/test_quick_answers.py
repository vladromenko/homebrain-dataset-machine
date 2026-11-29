"""Fast readbacks remain scoped evidence and never become hardware commands."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from homebrain.agent_runtime.quick_answers import execute, intent, saved
from homebrain.agent_runtime.runtime import Runtime


def test_questions_never_capture_an_action_or_an_unrelated_inquiry():
    assert intent('What should I do next?')==('next',None)
    assert intent('What can Tank see right now?')==('scene','tank')
    assert intent('Is the camera available for Tank?')==('view','tank')
    assert intent('Start recording')==(None,None)
    assert intent('Why was this episode rejected? Inspect validation code.')==(None,None)


def test_retained_quarantine_does_not_become_an_accepted_episode():
    result=saved(None,{'selected_receipts':[{'storage':'quarantine','receipt':{
        'status':'superseded','reason':'operator_rejected_first_episode','frames':539}}]})
    assert 'quarantine' in result and 'superseded' in result and '539' in result
    assert 'does not establish technical validation or scientific admission' in result


def test_operator_disposition_does_not_invent_historical_calibration_failure(monkeypatch):
    from homebrain.agent_runtime.quick_answers import rejection
    evidence = {'selected_receipts':[{'receipt':{'reason':'operator_rejected_first_episode','status':'superseded'}}],
                'native_validation_source':{'path':'recording.py','start_line':775,'revision':'current-revision'}}
    async def receipt(*args): return evidence
    async def episode(*args): return evidence
    monkeypatch.setattr('homebrain.agent_runtime.quick_answers.receipts',receipt)
    monkeypatch.setattr('homebrain.agent_runtime.tools.episode',episode)
    runtime = SimpleNamespace(lab=None,adapters={})
    message,sources = asyncio.run(rejection(runtime,{}))
    assert 'operator_rejected_first_episode' in message and 'not established' in message
    assert 'Current procedure: recording.py:775' in message and sources is evidence
    evidence['selected_receipts'][0]['receipt']['reason']='unknown_validator_reason'
    assert asyncio.run(rejection(runtime,{})) is None


def test_status_question_bypasses_model_and_writes_shared_history():
    history=[]
    store=SimpleNamespace(history=lambda *args:history.append(args),audit=lambda *args:None)
    runtime=Runtime({},store,None,'token')
    runtime.run=AsyncMock(side_effect=AssertionError('No model needed'))
    async def collect():
        return [event async for event in runtime.answer('What next?','operator',None)]
    events=asyncio.run(collect())
    assert 'Robots' in events[0]['text']
    assert events[1]['type']=='sources' and events[2]['route']=='native_readback'
    assert len(history)==2 and not runtime.queue.locked()


def test_unreachable_camera_availability_has_a_bounded_wait(monkeypatch):
    from homebrain.agent_runtime.quick_answers import view
    async def slow(*args):
        await asyncio.sleep(30)
        raise AssertionError('Deadline should cancel this read')
    monkeypatch.setattr('homebrain.native_adapters.camera.frame',slow)
    async def exercise():
        message,evidence = await asyncio.wait_for(view(SimpleNamespace(native=None),'tank'),1.5)
        assert 'timed out' in message and evidence['reason']=='readback_deadline'
    asyncio.run(exercise())


def test_setup_and_attended_receipts_never_answer_that_a_demonstration_saved():
    from homebrain.agent_runtime.evidence import receipts
    native=SimpleNamespace(request=AsyncMock(side_effect=AssertionError('Setup-only evidence needs no native episode request')))
    session={'robot_id':'so101','state':'prepared','native_ids':{'studio_dataset_id':'prepared-dataset'},
        'project_state':{},'receipts':[{'source':'station setup','path':'setup.json','sha256':'fixture'},
        {'source':'attended native check','status':'complete','frames':6381,'native_stop_generation':5}]}
    evidence=asyncio.run(receipts(SimpleNamespace(native=native),session))
    message=saved(session,evidence)
    assert evidence['selected_receipts']==[] and 'No saved native recording is verified' in message
    assert 'Setup and attended-check receipts do not establish' in message
    assert 'Native recording receipt retained' not in message and 'not reported' not in message
    native.request.assert_not_awaited()


def test_bound_raw_save_remains_recording_evidence_among_later_setup_receipts():
    from homebrain.agent_runtime.evidence import receipts
    session={'robot_id':'so101','state':'observe','native_ids':{},'project_state':{'operator':{'capture_state':{
        'studio':{'dataset_id':'dataset','episode_manifest':'native/episode.json','recording':{
            'episode_id':'episode-ours','frames':42,'frames_sha256':'raw-frames','episode_manifest_sha256':'manifest'}}}}},
        'receipts':[{'path':'setup-'+str(index)+'.json','source':'setup'} for index in range(5)]}
    evidence=asyncio.run(receipts(SimpleNamespace(native=None),session))
    message=saved(session,evidence)
    assert 'episode-ours' in message and '42 frames' in message and 'saved_raw' in message
    assert 'does not establish technical validation or scientific admission' in message


def test_smart_swarm_episode_aliases_query_the_exact_native_saved_episode():
    from homebrain.agent_runtime.evidence import receipts
    calls=[]
    async def request(owner,path):
        calls.append(path)
        if path.startswith('/api/episodes/'):
            return [{'id':'episode-ours','storage':'episodes','metadata':{'status':'complete','frames':123}}]
        return {'datasets':[]}
    session={'robot_id':'so101','state':'observe','native_ids':{'studio_dataset_id':'dataset-ours','native_episode_id':'episode-ours'},
        'project_state':{},'receipts':[{'path':'prepared.json','source':'setup'}]}
    evidence=asyncio.run(receipts(SimpleNamespace(native=SimpleNamespace(request=request)),session))
    assert calls[0]=='/api/episodes/dataset-ours?include_frames=false&episode_id=episode-ours'
    assert evidence['selected_receipts'][0]['receipt']['episode_id']=='episode-ours'
    assert 'status: complete' in saved(session,evidence)
