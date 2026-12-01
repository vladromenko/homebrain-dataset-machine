"""Offline native-state fixtures verify raw capture and exact auto-save recovery only."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
from homebrain.lab.service import Lab
from homebrain.lab import recovery,transitions


@pytest.fixture
def ordinary(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    session=asyncio.run(lab.select('demonstrations','so101-placement'))
    session.update(state='recording',permitted_actions=['finish_recording'])
    session['native_ids'].update(dataset_id='ds_ordinary',native_session_id='session-owned',episode_id='ep-owned')
    session['project_state']['input_mode']='leader'
    metadata={'episode_id':'ep-owned','dataset_id':'ds_ordinary','session_id':'session-owned',
              'status':'complete','frames':3,'frames_sha256':'a'*64,'source':'hardware'}
    recording={'active':False,'state':'stopped','hardware_open':False,'stop_errors':[],
               'dataset_id':'ds_ordinary','session_id':'session-owned','episode_id':'ep-owned','last_episode':deepcopy(metadata)}
    status={'recording':recording,'teleoperation':{'active':False},'hardware_stop_generation':7}
    rows=[{'id':'ep-owned','storage':'episodes','metadata':metadata}]
    async def request(service,path,body=None,**kwargs):
        assert service=='studio' and body is None,'Auto-save readback cannot issue a native write'
        if path=='/api/lab/status':return deepcopy(status)
        if path.startswith('/api/episodes/'):return deepcopy(rows)
        return {'id':'validation-fixture','state':'queued'}
    lab.native.request=AsyncMock(side_effect=request)
    lab.studio.validate=AsyncMock(return_value={'id':'validation-fixture','state':'queued'})
    lab.studio.stop_owned=AsyncMock(side_effect=AssertionError('Saved source discovery cannot send STOP'))
    lab.controls=SimpleNamespace(require=lambda scope:{'owner':'ordinary-browser'},
        leases=SimpleNamespace(complete=Mock(),finalize=Mock()),record_permit=AsyncMock(return_value='owned-operation'))
    lab.journal.save_session(session)
    return lab,session,status,rows


def test_ordinary_raw_start_keeps_pending_geometry_and_existing_native_record_permit(ordinary):
    lab,session,status,rows=ordinary
    geometry={'revision':11,'change_id':'unreviewed-overview','requires_recheck':True}
    lab.journal.profile('camera_geometry',geometry)
    status['teleoperation']['active']=True
    result={'active':True,'state':'preparing','dataset_id':'ds_ordinary','session_id':'new-native-session'}
    lab.native.request=AsyncMock(side_effect=[deepcopy(status),result]);lab.studio.native=lab.native
    asyncio.run(transitions.start(lab,session,{}))
    lab.controls.record_permit.assert_awaited_once()
    receipt=session['project_state']['capture_geometry']
    assert receipt['geometry']=={'revision':11,'change_id':'unreviewed-overview'}
    assert receipt['geometry_review']=='pending' and receipt['admission']=='not_assessed'
    assert receipt['scientific_station_qualification'] is False and receipt['metric_geometry_valid'] is False
    assert 'motor_training_eligible' not in receipt and 'outcome' not in session['project_state']
    assert lab.journal.profile('camera_geometry')==geometry
    write=lab.native.request.await_args_list[-1]
    assert write.args[1]=='/api/record/start' and write.args[2]['input_mode']=='leader'


def test_raw_geometry_exception_does_not_bypass_native_input_owner_or_stop_guard(ordinary):
    lab,session,status,rows=ordinary
    lab.journal.profile('camera_geometry',{'revision':11,'requires_recheck':True})
    status['teleoperation']['active']=True
    lab.controls.record_permit.side_effect=PermissionError('Native STOP generation changed')
    with pytest.raises(PermissionError,match='STOP generation changed'):
        asyncio.run(transitions.start(lab,session,{}))
    assert [call.args[1] for call in lab.native.request.await_args_list]==['/api/lab/status']
    assert 'capture_geometry' not in session['project_state'] and session['receipts']==[]


def test_completed_auto_finish_is_idempotent_read_only_and_preserves_exact_source(ordinary):
    lab,session,status,rows=ordinary
    first=asyncio.run(lab.studio.finish(session))
    second=asyncio.run(lab.studio.finish(session))
    assert first==second and first['already_saved'] is True and first['native_request_sent'] is False
    assert first['episode_id']=='ep-owned' and first['session_id']=='session-owned'
    assert session['project_state']['native_save_snapshot']==first['saved']['native_snapshot']
    assert not {'outcome','technical_check','scientific_admission'} & session['project_state'].keys()
    assert all(call.args[1]!='/api/lab/record/finish' for call in lab.native.request.await_args_list)
    lab.studio.stop_owned.assert_not_awaited()


def test_auto_end_and_reload_reach_same_saved_episode_without_partial_or_native_replay(ordinary):
    lab,session,status,rows=ordinary
    asyncio.run(recovery.refresh(lab,session))
    assert session['state']=='saved' and session['native_ids']['episode_id']=='ep-owned'
    assert not session['blockers'] and len(session['receipts'])==1
    saved=lab.journal.session(session['session_id'])
    resumed=Lab(lab.config)
    resumed.native=lab.native;resumed.studio=lab.studio;resumed.controls=lab.controls
    resumed.native.request=AsyncMock(side_effect=AssertionError('A saved raw attempt must not enqueue or poll validation'))
    asyncio.run(recovery.refresh(resumed,saved))
    assert saved['state']=='saved' and saved['native_ids']['episode_id']=='ep-owned'
    assert saved['permitted_actions']==['confirm_outcome','retry_validation']
    assert saved['project_state']['native_save_snapshot']==session['project_state']['native_save_snapshot']
    assert all(call.args[2:] in ((),(None,)) for call in lab.native.request.await_args_list)
    lab.studio.validate.assert_not_awaited()
    lab.studio.stop_owned.assert_not_awaited()


def test_unvalidated_raw_demo_allows_observed_outcome_and_next_without_technical_credit(ordinary):
    from homebrain.lab.progress import demonstrations,technically_valid,successful_motor
    lab,session,status,rows=ordinary
    rows[0]['metadata'].update(source='hardware',test_only=False)
    session['project_state']['started_at']=1
    asyncio.run(recovery.refresh(lab,session))
    lab.studio.validate.assert_not_awaited()
    assert session['pending_work']==[] and 'technical_validation' not in session['project_state']
    assert 'Native validation has not run' in session['instruction']
    asyncio.run(transitions.outcome(lab,session,{'outcome':'success','assisted':False}))
    assert session['permitted_actions']==['next_task','retry_validation']
    assert not technically_valid(session) and not successful_motor(session)
    asyncio.run(transitions.next_task(lab,session,{}))
    lab.journal.save_session(session)
    progress=demonstrations(lab.journal)
    assert progress['saved_raw']==1 and progress['technically_valid']==0
    assert progress['successful_unassisted_motor']==0
    assert progress['source_groups']['scientific_admission']=='not_assessed'
    assert session['native_ids']['episode_id']=='ep-owned'
    assert all(call.args[2:] in ((),(None,)) for call in lab.native.request.await_args_list)


@pytest.mark.parametrize('job_state',['completed','failed'])
def test_explicit_batch_validation_still_controls_technical_credit(ordinary,job_state):
    from homebrain.lab.progress import technically_valid,successful_motor
    lab,session,status,rows=ordinary
    rows[0]['metadata'].update(source='hardware',test_only=False)
    asyncio.run(recovery.refresh(lab,session))
    asyncio.run(transitions.outcome(lab,session,{'outcome':'success','assisted':False}))
    assert not technically_valid(session) and not successful_motor(session)
    asyncio.run(transitions.validate(lab,session,{}))
    lab.studio.validate.assert_awaited_once_with(session,retry=True)
    assert session['state']=='checking' and not technically_valid(session)
    lab.native.request=AsyncMock(return_value={'id':'validation-fixture','state':job_state})
    asyncio.run(recovery.validation(lab,session,status))
    assert technically_valid(session) is (job_state=='completed')
    assert successful_motor(session) is (job_state=='completed')
    assert session['native_ids']['episode_id']=='ep-owned'
    assert 'scientific_admission' not in session['project_state']


@pytest.mark.parametrize('project,task',[('demonstrations','so101-technical-hardware-check'),
                                        ('smart-swarm','component-pilot-1')])
def test_other_recording_routes_keep_automatic_native_validation(ordinary,project,task):
    lab,session,status,rows=ordinary
    session.update(project_id=project,task_id=task,state='saving')
    asyncio.run(recovery.studio_saving(lab,session))
    lab.studio.validate.assert_awaited_once_with(session)
    assert session['state']=='checking'
    assert session['pending_work']==[{'kind':'native_validation','native_job':{'id':'validation-fixture','state':'queued'}}]


def test_writer_open_without_samples_does_not_instruct_operator_to_demonstrate(ordinary):
    lab,session,status,rows=ordinary
    session.update(state='starting',permitted_actions=['finish_recording'])
    status['recording'].update(active=True,state='recording',hardware_open=True,frames_written=0)
    asyncio.run(recovery.studio(lab,session))
    assert session['state']=='starting' and session['permitted_actions']==['finish_recording']
    status['recording']['frames_written']=1
    asyncio.run(recovery.studio(lab,session))
    assert session['state']=='recording' and 'native leader arm' in session['instruction']
    assert all(call.args[2:] in ((),(None,)) for call in lab.native.request.await_args_list)


@pytest.mark.parametrize('failure',['foreign_session','foreign_dataset','no_start','other_episode','prior_episode',
    'quarantine','partial','other_catalog_session','other_catalog_dataset','other_catalog_episode',
    'missing_hash','zero_frames','ambiguous','hardware_open','stop_error'])
def test_inactive_finish_rejects_foreign_partial_ambiguous_and_invalid_source_without_post(ordinary,failure):
    lab,session,status,rows=ordinary
    recording=status['recording'];metadata=rows[0]['metadata']
    if failure=='foreign_session':recording['session_id']='another-native-session'
    if failure=='foreign_dataset':recording['dataset_id']='another-dataset'
    if failure=='no_start':session['native_ids'].pop('native_session_id')
    if failure=='other_episode':session['native_ids']['episode_id']='ep-other'
    if failure=='prior_episode':session['project_state']['previous_episode']={'episode_id':'ep-owned'}
    if failure=='quarantine':rows[0]['storage']='quarantine'
    if failure=='partial':metadata['status']='incomplete'
    if failure=='other_catalog_session':metadata['session_id']='other-native-session'
    if failure=='other_catalog_dataset':metadata['dataset_id']='other-dataset'
    if failure=='other_catalog_episode':rows[0]['id']='ep-other';metadata['episode_id']='ep-other'
    if failure=='missing_hash':metadata.pop('frames_sha256')
    if failure=='zero_frames':metadata['frames']=0
    if failure=='ambiguous':rows.append(deepcopy(rows[0]))
    if failure=='hardware_open':recording['hardware_open']=True
    if failure=='stop_error':recording['stop_errors']=['unconfirmed']
    with pytest.raises((ValueError,PermissionError)):asyncio.run(lab.studio.finish(session))
    assert 'finish_requested' not in session['project_state']
    assert all(call.args[1]!='/api/lab/record/finish' for call in lab.native.request.await_args_list)
    lab.studio.stop_owned.assert_not_awaited()


def test_bound_native_snapshot_cannot_change_after_reload_or_duplicate_finish(ordinary):
    lab,session,status,rows=ordinary
    asyncio.run(lab.studio.finish(session))
    lab.journal.save_session(session)
    restored=lab.journal.session(session['session_id'])
    rows[0]['metadata']['frames_sha256']='b'*64
    with pytest.raises(ValueError,match='already bound native save changed'):
        asyncio.run(lab.studio.finish(restored))
    assert restored['project_state']['native_save_snapshot']['frames_sha256']=='a'*64
    lab.studio.stop_owned.assert_not_awaited()


def test_same_dataset_foreign_inactive_source_never_becomes_our_save(ordinary):
    lab,session,status,rows=ordinary
    status['recording']['session_id']='foreign-session'
    rows[0]['metadata']['session_id']='foreign-session'
    assert asyncio.run(lab.studio.saved(session)) is None
    assert 'native_save_snapshot' not in session['project_state']
    lab.studio.stop_owned.assert_not_awaited()


def test_current_active_finish_preserves_original_scoped_native_request(ordinary):
    lab,session,status,rows=ordinary
    status['recording'].update(active=True,state='recording',hardware_open=True)
    lab.native.request=AsyncMock(side_effect=[status,{'state':'saving'}]);lab.studio.native=lab.native
    assert asyncio.run(lab.studio.finish(session))=={'state':'saving'}
    assert lab.native.request.await_args_list[-1].args==('studio','/api/lab/record/finish',
        {'dataset_id':'ds_ordinary','session_id':'session-owned'})


def test_stopped_incomplete_capture_is_retained_and_never_reported_saved(ordinary):
    lab,session,status,rows=ordinary
    status['recording']['last_episode']['status']='incomplete'
    rows[0]['metadata']['status']='incomplete'
    asyncio.run(recovery.studio(lab,session))
    assert session['state']=='incomplete' and 'native_save_snapshot' not in session['project_state']
    assert session['receipts'][0]['native_recording']['last_episode']['status']=='incomplete'
    lab.studio.validate.assert_not_awaited()
