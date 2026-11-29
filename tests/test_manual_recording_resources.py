"""Record preparation consumes real full resource inventory, not compact control status."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from homebrain.lab.contracts import SessionSnapshot
from homebrain.lab.manual import prepare_recording
from homebrain.lab.service import Lab


def test_manual_record_checks_full_native_inventory_before_binding_dataset(tmp_path,monkeypatch):
    from homebrain.lab import storage
    monkeypatch.setattr(storage,'require',lambda *args:{'verified':True})
    lab=Lab({'runtime':str(tmp_path)})
    session=SessionSnapshot(session_id='manual-resource-check',project_id='manual-control',task_id='manual-so101',
        robot_id='so101',domain='physical',instruction='Technical fixture.',state='enabled',
        project_state={'control_only':True,'input_mode':'manual'}).model_dump()
    entry={'owned':True,'input_epoch':'focused'}
    lab.controls=SimpleNamespace(require=lambda _:entry,
        leases=SimpleNamespace(entries={'owner':{'session_id':session['session_id']}}))
    full={'hardware_stop_generation':7,'teleoperation':{'active':True},'recording':{'active':False},
        'resources':{'device_inventory':{key:{'present':True} for key in ('follower','top','wrist')}},
        'preview':{'active':True,'cameras':{key:{'connected':True,'last_frame_age_ms':10} for key in ('top','wrist')}}}
    async def request(owner,path,*args,**kwargs):
        if path=='/api/status?preparation=resources':return full
        if path=='/api/lab/lease':return {'active':{'operation_id':'owner'}}
        if path=='/api/lab/status':return {**full,'resources':{'inspection':'Run native preflight when preparing'}}
        raise AssertionError('Unexpected native operation '+path)
    lab.native.request=AsyncMock(side_effect=request)
    lab.studio.bind_dataset=AsyncMock(return_value={'nonactuating':True})
    asyncio.run(prepare_recording(lab,session,{'expected_native_generation':7,'expected_input_epoch':'focused'}))
    lab.studio.bind_dataset.assert_awaited_once()
    assert session['permitted_actions']==['start_recording']
    assert [call.args[1] for call in lab.native.request.await_args_list]==['/api/status?preparation=resources','/api/lab/lease']
