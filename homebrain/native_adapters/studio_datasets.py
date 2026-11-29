"""Explicit ordinary recording choices reuse the native catalog and writer."""
import re


def ordinary(dataset):
    settings = dataset.get('settings', {})
    return (dataset.get('source') == 'hardware' and not dataset.get('test_only')
            and dataset.get('camera_mode') in ('two_camera', 'wrist_only')
            and dataset.get('data_kind') not in ('technical_hardware_check','synthetic_test')
            and settings.get('recording_protocol') != 'technical_hardware_check'
            and not dataset.get('name', '').startswith('Smart Swarm /'))


async def catalog(native):
    status = await native.request('studio', '/api/status?catalog=recording')
    return [{**{key: row.get(key) for key in ('dataset_id', 'name', 'task', 'camera_mode', 'cameras', 'episodes')},
             'recording_protocol':row.get('settings',{}).get('recording_protocol')}
            for row in status['datasets'] if ordinary(row)]


async def choose(studio, session, task, arguments):
    choice = arguments.get('dataset_choice')
    if choice is None:
        return None
    if session.get('project_id') not in ('manual-control', 'demonstrations') or task.get('dataset_intent') != 'human_motor_demonstration':
        raise ValueError('Project and technical datasets retain their native bindings')
    if not isinstance(choice, dict):
        raise ValueError('Choose an existing native dataset or create a named dataset')
    if set(choice) == {'dataset_id'} and re.fullmatch(r'ds_[a-f0-9]{16}', str(choice['dataset_id'])):
        rows = await catalog(studio.native)
        dataset = next((row for row in rows if row['dataset_id'] == choice['dataset_id']), None)
        if dataset is None:
            raise ValueError('The selected ordinary hardware dataset is unavailable; refresh the native catalog')
        if dataset.get('recording_protocol') and session['project_state'].get('input_mode','leader') != 'leader':
            raise ValueError('Preserve this existing native protocol with Physical leader; use a separate dataset for manual collection')
    elif set(choice) == {'name', 'camera_mode'}:
        name = choice['name']
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 200 or name.strip().startswith('Smart Swarm /'):
            raise ValueError('Use a dataset name of 1–200 characters outside the Smart Swarm project namespace')
        if choice['camera_mode'] not in ('two_camera', 'wrist_only'):
            raise ValueError('Choose the native two-camera or wrist-only recording mode')
        dataset = await studio.native.request('studio', '/api/datasets', {
            'name': name.strip(), 'task': task['title'], 'source': 'hardware',
            'camera_mode': choice['camera_mode'], 'target_episodes': 1})
    else:
        raise ValueError('Choose one existing native dataset or one named dataset')
    session['project_state']['recording_dataset'] = dataset
    return {'dataset_id': dataset['dataset_id'], 'purpose': 'development',
            'camera_roles': dataset.get('cameras') or (['wrist'] if dataset['camera_mode'] == 'wrist_only' else ['top', 'wrist'])}
