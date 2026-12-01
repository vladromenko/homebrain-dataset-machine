"""Nonphysical control-only checks use a fake native boundary, never robot hardware."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.service import Lab
from homebrain.lab.manual import select,enable
from evaluation.motion_policy_fixture import policy


@pytest.mark.parametrize('robot',['so101','tank','rosmaster'])
def test_manual_selection_does_not_create_a_native_dataset_or_collection(tmp_path,robot):
    calls=[]
    async def request(owner,path,body=None):
        calls.append((owner,path,body))
        return {'hardware_stop_generation':7,'generation':7}
    lab=Lab({'runtime':str(tmp_path)})
    lab.native=SimpleNamespace(request=request)
    session=asyncio.run(select(lab,robot))
    assert session['project_state']['control_only'] and session['native_ids']=={}
    assert session['permitted_actions']==['enable_control'] and len(calls)==1
    assert all(body is None for _,_,body in calls)


def test_tank_manual_enable_retains_native_fence_without_collection(tmp_path):
    calls=[]
    async def request(owner,path,body=None):
        calls.append((path,body))
        if path=='/api/lab/motion-policy':return policy()
        return {'session_id':'fixture-native'} if body else {'generation':7}
    lab=Lab({'runtime':str(tmp_path)})
    lab.native=SimpleNamespace(request=request)
    entry={'owner':'fixture-browser','input_epoch':'focus'}
    lab.controls=SimpleNamespace(require=lambda session:entry)
    session={'session_id':'fixture','robot_id':'tank','project_state':{},'native_ids':{}}
    asyncio.run(enable(lab,session,{'expected_native_generation':7,'expected_input_epoch':'focus'}))
    payload=calls[-1][1]
    assert payload['record'] is False and 'collection_id' not in payload
    assert payload['expected_generation']==7 and session['state']=='enabled'


def test_manual_enable_cannot_refresh_away_stop_or_focus_changes(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    lab.native=SimpleNamespace(request=AsyncMock(return_value=policy()))
    lab.controls=SimpleNamespace(require=lambda session:{'input_epoch':'new'})
    session={'robot_id':'tank'}
    with pytest.raises(PermissionError,match='focus changed'):
        asyncio.run(enable(lab,session,{'expected_native_generation':7,'expected_input_epoch':'old'}))
    lab.native.request.assert_awaited_once_with('explorer','/api/lab/motion-policy')


@pytest.mark.parametrize('task,blocked',[('tank-docking',False),('so101-placement',False),('so101-technical-hardware-check',True)])
def test_common_geometry_scopes_ordinary_raw_and_technical_recording(tmp_path,monkeypatch,task,blocked):
    from homebrain.lab.transitions import start
    lab=Lab({'runtime':str(tmp_path)})
    lab.native.request=AsyncMock(return_value=policy())
    session=asyncio.run(lab.select('demonstrations',task))
    lab.journal.profile('camera_geometry',{'requires_recheck':True,'revision':4})
    lab.controls=SimpleNamespace(require=lambda scope:{'owner':'fixture'})
    native=AsyncMock(return_value={'accepted':True})
    lab.studio.start=native
    monkeypatch.setattr('homebrain.lab.transitions.tank_start',native)
    if blocked:
        with pytest.raises(ValueError,match='overview references'):asyncio.run(start(lab,session,{}))
        native.assert_not_called()
    else:
        asyncio.run(start(lab,session,{}));native.assert_awaited_once()
