"""Ordinary dataset reuse never alters project allocations or invokes hardware."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab import catalog as tasks
from homebrain.lab.journal import Journal
from homebrain.native_adapters.studio import Studio
from homebrain.native_adapters.studio_datasets import catalog,ordinary

DID='ds_0123456789abcdef'


def native_dataset(**fields):
    return {'dataset_id':DID,'name':'Existing human wrist demonstrations','source':'hardware',
            'camera_mode':'wrist_only','cameras':['wrist'],'task':'Existing native task','episodes':12,**fields}


def test_catalog_is_native_read_only_and_excludes_project_technical_and_synthetic():
    rows=[native_dataset(),native_dataset(source='synthetic_test'),native_dataset(name='Smart Swarm / pilot'),
          native_dataset(data_kind='technical_hardware_check'),native_dataset(settings={'recording_protocol':'technical_hardware_check'})]
    native=SimpleNamespace(request=AsyncMock(return_value={'datasets':rows}))
    result=asyncio.run(catalog(native))
    assert len(result)==1 and result[0]['dataset_id']==DID and result[0]['cameras']==['wrist']
    native.request.assert_awaited_once_with('studio','/api/status?catalog=recording')


def test_explicit_existing_dataset_preserves_identity_task_cameras_and_metadata(tmp_path):
    original=native_dataset()
    native=SimpleNamespace(request=AsyncMock(return_value={'datasets':[original]}))
    journal=Journal(tmp_path/'journal.sqlite');studio=Studio(native,journal)
    session={'project_id':'manual-control','project_state':{},'native_ids':{}}
    task=next(row for row in tasks.tasks() if row['task_id']=='so101-placement')
    result=asyncio.run(studio.bind_dataset(session,task,{'dataset_choice':{'dataset_id':DID}}))
    assert session['native_ids']['dataset_id']==DID and result['profile']['camera_roles']==['wrist']
    assert session['project_state']['recording_dataset']['task']=='Existing native task'
    assert original==native_dataset()
    native.request.assert_awaited_once_with('studio','/api/status?catalog=recording')
    assert journal.profile('so101-demonstrations') is None


def test_named_dataset_uses_original_native_creation_contract(tmp_path):
    native=SimpleNamespace(request=AsyncMock(return_value=native_dataset(name='My recording')))
    studio=Studio(native,Journal(tmp_path/'journal.sqlite'))
    task=next(row for row in tasks.tasks() if row['task_id']=='so101-placement')
    session={'project_id':'demonstrations','project_state':{},'native_ids':{}}
    asyncio.run(studio.bind_dataset(session,task,{'dataset_choice':{'name':' My recording ','camera_mode':'wrist_only'}}))
    native.request.assert_awaited_once_with('studio','/api/datasets',{'name':'My recording','task':task['title'],
        'source':'hardware','camera_mode':'wrist_only','target_episodes':1})


@pytest.mark.parametrize('choice',[{'dataset_id':'../native'},{'dataset_id':DID,'name':'mixed'},
    {'name':'','camera_mode':'two_camera'},{'name':'Smart Swarm / overwrite','camera_mode':'two_camera'},
    {'name':'invalid mode','camera_mode':'other'},'invalid'])
def test_invalid_selection_has_no_native_effect(tmp_path,choice):
    native=SimpleNamespace(request=AsyncMock())
    studio=Studio(native,Journal(tmp_path/'journal.sqlite'))
    session={'project_id':'demonstrations','project_state':{},'native_ids':{}}
    task=next(row for row in tasks.tasks() if row['task_id']=='so101-placement')
    with pytest.raises(ValueError):asyncio.run(studio.bind_dataset(session,task,{'dataset_choice':choice}))
    native.request.assert_not_awaited()


def test_technical_task_cannot_change_to_human_dataset(tmp_path):
    native=SimpleNamespace(request=AsyncMock())
    studio=Studio(native,Journal(tmp_path/'journal.sqlite'))
    session={'project_id':'demonstrations','project_state':{},'native_ids':{}}
    with pytest.raises(ValueError):
        asyncio.run(studio.bind_dataset(session,tasks.technical_check(),{'dataset_choice':{'dataset_id':DID}}))
    native.request.assert_not_awaited()


def test_original_wrist_protocol_is_available_with_its_original_leader_mode(tmp_path):
    native=SimpleNamespace(request=AsyncMock(return_value={'datasets':[native_dataset(
        settings={'recording_protocol':'wrist_active_observation_v3_direct_follow'})]}))
    studio=Studio(native,Journal(tmp_path/'journal.sqlite'))
    task=next(row for row in tasks.tasks() if row['task_id']=='so101-placement')
    session={'project_id':'demonstrations','project_state':{'input_mode':'leader'},'native_ids':{}}
    asyncio.run(studio.bind_dataset(session,task,{'dataset_choice':{'dataset_id':DID}}))
    assert session['native_ids']['dataset_id']==DID
    assert session['project_state']['recording_dataset']['recording_protocol']=='wrist_active_observation_v3_direct_follow'
    native.request.assert_awaited_once_with('studio','/api/status?catalog=recording')


def test_manual_input_does_not_silently_change_original_recording_protocol(tmp_path):
    native=SimpleNamespace(request=AsyncMock(return_value={'datasets':[native_dataset(
        settings={'recording_protocol':'wrist_active_observation_v3_direct_follow'})]}))
    studio=Studio(native,Journal(tmp_path/'journal.sqlite'))
    task=next(row for row in tasks.tasks() if row['task_id']=='so101-placement')
    session={'project_id':'manual-control','project_state':{'input_mode':'manual'},'native_ids':{}}
    with pytest.raises(ValueError,match='Preserve this existing native protocol'):
        asyncio.run(studio.bind_dataset(session,task,{'dataset_choice':{'dataset_id':DID}}))
    assert not session['native_ids']
    assert all(call.args[1]=='/api/status?catalog=recording' for call in native.request.await_args_list)
