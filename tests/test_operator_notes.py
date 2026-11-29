"""Explicit notes are deterministic and never enter the model or motor path."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.store import Store
from homebrain.memory_context import retrieve
from homebrain.agent_runtime.notes import parse,apply
from homebrain.agent_runtime.runtime import Runtime


def test_remember_correct_forget_preserve_scope_and_supersession_after_restart(tmp_path):
    store = Store(str(tmp_path/'notes.sqlite'))
    session = {'project_id':'demo','robot_id':'so101','task_id':'placement'}
    result = apply(store,parse('Remember for this task: Use the blue tray.'),session)
    rows = retrieve(Store(store.path),'demo','so101','placement')
    assert len(rows)==1 and 'task · demo · placement' in result['message']
    old = rows[0]['id']
    apply(store,parse(f'Correct note {old}: Use the green tray.'),session)
    current = retrieve(store,'demo','so101','placement')
    assert len(current)==1 and 'green tray' in current[0]['text']
    assert not retrieve(store,'demo','so101','other-task')
    apply(store,parse(f'Forget note {current[0]["id"]}'),session)
    assert not retrieve(store,'demo','so101','placement')


def test_device_note_never_follows_another_robot(tmp_path):
    store = Store(str(tmp_path/'notes.sqlite'))
    apply(store,parse('Remember for this robot: Check the gripper cable.'),{'robot_id':'so101'})
    note = retrieve(store,device='so101')[0]
    assert not retrieve(store,device='tank')
    with pytest.raises(PermissionError):apply(store,parse(f'Forget note {note["id"]}'),{'robot_id':'tank'})


def test_explicit_preference_is_saved_without_model_or_extra_confirmation(tmp_path):
    store = Store(str(tmp_path/'notes.sqlite'))
    runtime = Runtime({},store,None,'token')
    runtime.run = AsyncMock(side_effect=AssertionError('No model required'))
    async def exercise():
        return [event async for event in runtime.answer('Remember that I prefer short English replies.','operator',None)]
    events = asyncio.run(exercise())
    assert 'Saved note' in events[0]['text'] and 'preference' in events[0]['text']
    assert retrieve(Store(store.path),query='English')[0]['scope']=='preference'
