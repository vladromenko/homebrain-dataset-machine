"""Technical incident evidence never reuses a placement demonstration binding."""
import asyncio
from types import SimpleNamespace

from homebrain.lab import catalog
from homebrain.lab.journal import Journal
from homebrain.native_adapters.studio import Studio


def test_technical_task_is_in_existing_catalog_without_placement_intent():
    tasks = catalog.tasks()
    assert len([task for task in tasks if task['task_id']=='so101-technical-hardware-check']) == 1
    technical = next(task for task in tasks if task['task_id']=='so101-technical-hardware-check')
    assert technical['project_id'] == 'demonstrations'
    assert technical['dataset_intent'] == 'technical_hardware_check'
    assert technical['eligibility'] == 'never_training_demonstration' and technical['split'] == 'excluded'
    assert technical['native'] == {'recording_actor':'codex_agent','user_attended_authorization':True,'training_demonstration':False}
    assert all(task['dataset_intent']=='human_motor_demonstration' for task in tasks if task['task_id'] in catalog.RECIPES)


def test_technical_binding_creates_separate_truthful_native_dataset_and_caches(tmp_path):
    journal = Journal(tmp_path/'lab.sqlite')
    original = {'dataset_id':'ds_existing_demonstrations','purpose':'development','camera_roles':['top','wrist']}
    journal.profile('so101-demonstrations', original)
    calls = []
    async def request(service, endpoint, body):
        calls.append((service, endpoint, body))
        return {'dataset_id':'ds_technical'}
    studio = Studio(SimpleNamespace(request=request), journal)
    session = {'native_ids':{},'project_state':{}}
    task = catalog.technical_check()
    first = asyncio.run(studio.bind_dataset(session, task))
    second = asyncio.run(studio.bind_dataset(session, task))
    assert first == second and len(calls) == 1
    assert calls[0][:2] == ('studio','/api/datasets')
    body = calls[0][2]
    assert body['source'] == 'hardware' and body['camera_mode'] == 'two_camera'
    assert body['recording_protocol'] == 'technical_hardware_check' and body['recording_actor'] == 'codex_agent'
    assert body['user_attended_authorization'] is True and body['training_demonstration'] is False
    assert body['recording_outcome'] == 'unknown' and body['assisted'] is True
    assert 'technical_hardware_check' in body['task']
    assert journal.profile('so101-demonstrations') == original
    assert journal.profile('so101-technical-hardware-check')['dataset_id'] == 'ds_technical'
    assert session['native_ids']['dataset_id'] == 'ds_technical'
    assert session['project_state']['technical_check']['recording_actor'] == 'codex_agent'


def test_default_binding_keeps_original_creation_contract_and_no_technical_claim(tmp_path):
    journal = Journal(tmp_path/'lab.sqlite')
    calls = []
    async def request(service, endpoint, body):
        calls.append(body)
        return {'dataset_id':'ds_default'}
    studio = Studio(SimpleNamespace(request=request), journal)
    session = {'native_ids':{},'project_state':{}}
    task = next(task for task in catalog.tasks() if task['task_id']=='so101-placement')
    asyncio.run(studio.bind_dataset(session, task))
    assert calls == [{'name':'Homebrain Lab / development demonstrations','task':task['title'],
                      'source':'hardware','camera_mode':'two_camera','target_episodes':1}]
    assert journal.profile('so101-demonstrations')['dataset_id'] == 'ds_default'
    assert journal.profile('so101-technical-hardware-check') is None
    assert 'technical_check' not in session['project_state']
