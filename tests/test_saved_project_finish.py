"""Completed own saves can be reconciled after closing the operator browser."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from homebrain.lab.project_native import control


def boundary():
    ack={'active':True,'dataset_id':'ds_a','session_id':'native-own'}
    session={'session_id':'pilot','revision':7,'robot_id':'so101',
        'native_ids':{'studio_dataset_id':'ds_a'},
        'project_state':{'homebrain_operations':[{'status':'accepted','native_acknowledgement':ack}]}}
    recording={'active':False,'state':'stopped','hardware_open':False,'dataset_id':'ds_a',
        'session_id':'native-own','episode_id':'episode-own','last_episode':{
            'status':'complete','dataset_id':'ds_a','session_id':'native-own','episode_id':'episode-own','frames':849}}
    lab=SimpleNamespace(snapshot=AsyncMock(return_value=session),
        native=SimpleNamespace(request=AsyncMock(return_value={'recording':recording})),
        controls=SimpleNamespace(require=Mock(side_effect=PermissionError('No browser focus')),leases=Mock()),
        journal=SimpleNamespace(profile=Mock()))
    request=SimpleNamespace(action='finish_recording',session_id='pilot',expected_revision=7,arguments={})
    return lab,request,session,recording


def test_saved_finish_needs_no_live_control_client_and_sends_no_native_command():
    lab,request,session,recording=boundary()
    before=deepcopy(recording)
    asyncio.run(control(lab,request))
    lab.controls.require.assert_not_called()
    lab.controls.leases.finalize.assert_not_called()
    lab.native.request.assert_awaited_once_with('studio','/api/lab/status')
    lab.journal.profile.assert_called_once_with('finalize:pilot',{
        'dataset_id':'ds_a','session_id':'native-own','episode_id':'episode-own','finish_intent':True})
    assert recording==before


@pytest.mark.parametrize('change',['foreign-session','foreign-episode','missing-start','saving','open','empty'])
def test_saved_finish_rejects_foreign_or_unfinished_recordings_without_stopping_them(change):
    lab,request,session,recording=boundary()
    if change=='foreign-session':recording['session_id']='another-writer'
    if change=='foreign-episode':recording['last_episode']['episode_id']='another-episode'
    if change=='missing-start':session['project_state']['homebrain_operations']=[]
    if change=='saving':recording['state']='saving'
    if change=='open':recording['hardware_open']=True
    if change=='empty':recording['last_episode']['frames']=0
    with pytest.raises(PermissionError,match='completed native save'):
        asyncio.run(control(lab,request))
    lab.controls.require.assert_not_called()
    lab.controls.leases.finalize.assert_not_called()
    lab.journal.profile.assert_not_called()
    lab.native.request.assert_awaited_once_with('studio','/api/lab/status')
