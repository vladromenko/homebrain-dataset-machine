"""Delayed ASR and typed commands share native STOP/lease fences; no hardware is used."""
import asyncio
import copy
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.store import Store
from homebrain.agent_runtime.intent_fence import capture
from homebrain.agent_runtime.commands import execute


def fixture(tmp_path):
    session={'session_id':'selected','project_id':'demonstrations','task_id':'so101-placement','robot_id':'so101',
             'revision':2,'permitted_actions':['enable_control'],'readiness':{'native_stop_generation':3,'input_epoch':'input-before'}}
    async def snapshot(_):return copy.deepcopy(session)
    lab=SimpleNamespace(snapshot=snapshot,action=AsyncMock(return_value={'status':'accepted','message':'Fixture only'}),emergency_stop=AsyncMock())
    return SimpleNamespace(lab=lab,store=Store(str(tmp_path/'memory.sqlite'))),session


@pytest.mark.parametrize('changed',[{'native_stop_generation':4},{'input_epoch':'new-focus'}])
def test_delayed_utterance_cannot_refresh_over_stop_or_new_focus(tmp_path,changed):
    runtime,session=fixture(tmp_path)
    async def exercise():
        token=await capture(runtime,'selected')
        session['readiness'].update(changed)
        with pytest.raises(PermissionError,match='STOP or control ownership changed'):
            await execute(runtime,'Enable control','selected',intent_token=token)
    asyncio.run(exercise());runtime.lab.action.assert_not_called()


def test_current_command_and_stale_display_use_the_original_fence(tmp_path):
    runtime,session=fixture(tmp_path)
    async def exercise():
        token=await capture(runtime,'selected')
        await execute(runtime,'Enable control','selected',intent_token=token)
        request=runtime.lab.action.call_args.args[0]
        assert request.arguments=={'expected_native_generation':3,'expected_input_epoch':'input-before'}
        token=await capture(runtime,'selected',observed={'revision':1,'native_stop_generation':2})
        with pytest.raises(PermissionError,match='before this command'):await execute(runtime,'Enable control','selected',intent_token=token)
    asyncio.run(exercise());assert runtime.lab.action.await_count==1


def test_view_change_rejects_enable_but_stop_does_not_wait_for_intent(tmp_path):
    runtime,session=fixture(tmp_path)
    view={'robot_id':'so101','domain':'physical','route':'Robots'}
    async def exercise():
        token=await capture(runtime,'selected',view)
        changed={**view,'robot_id':'tank'}
        with pytest.raises(PermissionError,match='viewed target changed'):await execute(runtime,'Enable control','selected',changed,token)
        await execute(runtime,'Stop','selected',changed)
    asyncio.run(exercise());runtime.lab.action.assert_not_called();runtime.lab.emergency_stop.assert_awaited_once_with('tank')
