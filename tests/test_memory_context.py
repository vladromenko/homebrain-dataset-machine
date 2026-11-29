"""Memory correction and device invalidation must preserve unrelated knowledge."""
from homebrain.store import Store
from homebrain.memory_context import attach, retrieve, supersede, invalidate_device
from homebrain.voice_benchmark import score


def test_restart_scope_correction_and_geometry_invalidation(tmp_path):
    path = str(tmp_path/'memory.sqlite')
    store = Store(path)
    preference = store.remember('preference', 'Use English', 'operator')
    attach(store, preference, verification='operator_confirmed', confidence=1)
    old = store.remember('project', 'Old procedure', 'receipt-old')
    attach(store, old, project='swarm', commit='old', verification='verified')
    new = store.remember('project', 'Corrected procedure', 'receipt-new')
    attach(store, new, project='swarm', commit='new', verification='verified')
    supersede(store, old, new)
    geometry = store.remember('lab', 'Camera workspace geometry', 'measured-marker')
    attach(store, geometry, device='camera-usb', dependencies={'geometry_revision':1})
    restarted = Store(path)
    assert {row['id'] for row in retrieve(restarted, 'other')} == {preference}
    assert {row['id'] for row in retrieve(restarted, 'swarm')} == {preference, new}
    assert geometry in {row['id'] for row in retrieve(restarted, 'swarm', 'camera-usb')}
    invalidate_device(restarted, 'camera-usb', 'viewpoint changed')
    assert {row['id'] for row in retrieve(restarted, 'swarm', 'camera-usb')} == {preference, new}


def test_speech_score_counts_real_errors_without_a_fake_accuracy_floor():
    assert score('check gripper calibration', 'check gripper calibration')['word_error_rate'] == 0
    assert score('check gripper calibration', '')['word_error_rate'] == 1
    assert score('check gripper calibration', 'check calibration')['word_errors'] == 1


def test_source_change_and_task_scope_expire_only_dependent_summary(tmp_path):
    from homebrain.memory_context import invalidate_source
    store = Store(str(tmp_path/'memory.sqlite'))
    procedure = store.remember('project','Validated source summary','source')
    attach(store,procedure,project='demonstrations',dependencies={
        'source_path':'/approved/validator.py','source_sha256':'old','source_commit':'same-commit','task_id':'placement'})
    preference = store.remember('preference','Use English','operator')
    attach(store,preference)
    assert procedure not in {row['id'] for row in retrieve(store,'demonstrations',task='docking')}
    assert procedure in {row['id'] for row in retrieve(store,'demonstrations',task='placement')}
    invalidate_source(store,'/approved/validator.py','same-commit','new-hash')
    assert {row['id'] for row in retrieve(store,'demonstrations',task='placement')}=={preference}


def test_older_relevant_task_survives_eight_newer_unrelated_notes_and_restart(tmp_path):
    store = Store(str(tmp_path/'memory.sqlite'))
    preference = store.remember('preference','Use English and metres','operator')
    attach(store,preference)
    procedure = store.remember('task','Inspect gripper zero offset before placement','operator')
    attach(store,procedure,project='demo',device='so101',dependencies={'task_id':'placement'})
    for index in range(12):
        other = store.remember('task',f'Gripper offset in unrelated task {index}','operator')
        attach(store,other,project='demo',device='so101',dependencies={'task_id':'other-'+str(index)})
    restarted = Store(store.path)
    rows = retrieve(restarted,'demo','so101','placement',query='gripper zero offset',limit=3)
    assert {row['id'] for row in rows} == {preference,procedure}
    assert procedure not in {row['id'] for row in retrieve(restarted,'demo','tank','placement',query='gripper')}


def test_actual_question_changes_rank_after_scoping_and_fts_tracks_forget(tmp_path):
    store = Store(str(tmp_path/'memory.sqlite'))
    gripper = store.remember('project','Gripper calibration zero offset and alignment','operator')
    attach(store,gripper,project='demo',device='so101')
    lighting = store.remember('project','Workspace lighting exposure brightness','operator')
    attach(store,lighting,project='demo',device='so101')
    assert retrieve(store,'demo','so101',query='gripper calibration',limit=1)[0]['id'] == gripper
    assert retrieve(store,'demo','so101',query='workspace lighting',limit=1)[0]['id'] == lighting
    store.forget(lighting)
    replacement = store.remember('lab','New global operator note','operator')
    assert replacement in {row['id'] for row in retrieve(store,'other',query='operator')}


def test_memory_tool_uses_its_query_and_server_issued_device_task_scope(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from homebrain.agent_runtime.tools import invoke
    store = Store(str(tmp_path/'memory.sqlite'))
    desired = store.remember('project','Grip calibration procedure','operator')
    attach(store,desired,project='demo',device='so101',dependencies={'task_id':'placement'})
    other = store.remember('project','Tank lidar calibration','operator')
    attach(store,other,project='demo',device='tank')
    async def snapshot(identifier):return {'project_id':'demo','robot_id':'so101','task_id':'placement'}
    runtime = SimpleNamespace(store=store,lab=SimpleNamespace(snapshot=snapshot),requests={
        'issued':{'selection':'session','role':'knowledge','text':'lighting','sources':[]}})
    result = asyncio.run(invoke(runtime,'issued','memory',{'query':'grip calibration'},{}))
    assert [row['id'] for row in result['memory']] == [desired]
    assert result['retrieval'] == 'scoped_lexical_fts5'


def test_settings_correction_keeps_task_device_and_source_invalidation(tmp_path):
    from homebrain.memory_context import correct,invalidate_source
    store = Store(str(tmp_path/'notes.sqlite'))
    old = store.remember('task','Old tray procedure','source')
    attach(store,old,project='demo',device='so101',dependencies={
        'task_id':'placement','source_path':'/approved/procedure.py','source_sha256':'original'})
    new = correct(store,old,'Corrected tray procedure')
    assert [row['id'] for row in retrieve(store,'demo','so101','placement')] == [new]
    assert not retrieve(store,'demo','tank','placement')
    assert not retrieve(store,'demo','so101','other-task')
    invalidate_source(store,'/approved/procedure.py','new-revision','changed')
    assert not retrieve(store,'demo','so101','placement')
