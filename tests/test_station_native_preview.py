"""Common station capture connects Studio's existing explicit camera-only preview."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.native_adapters.studio import Studio


@pytest.mark.parametrize('active',[False,True])
def test_setup_uses_only_existing_native_preview_without_motor_or_record_start(active):
    preview={'active':active,'camera_only':True,'torque_enabled':False}
    status={'preview':preview,'teleoperation':{'active':False},'recording':{'active':False}}
    ready={**preview,'active':True}
    native=SimpleNamespace(request=AsyncMock(side_effect=[status,ready]))
    result=asyncio.run(Studio(native,None).setup_preview())
    assert result==(preview if active else ready)
    paths=[call.args for call in native.request.await_args_list]
    assert paths==[('studio','/api/lab/status')]+([] if active else [('studio','/api/preview/start',{})])


@pytest.mark.parametrize('owner',['teleoperation','recording'])
def test_station_capture_preserves_an_existing_native_owner(owner):
    status={'preview':{'active':False},'teleoperation':{'active':False},'recording':{'active':False}}
    status[owner]['active']=True
    native=SimpleNamespace(request=AsyncMock(return_value=status))
    with pytest.raises(PermissionError,match='Finish native'):
        asyncio.run(Studio(native,None).setup_preview())
    native.request.assert_awaited_once_with('studio','/api/lab/status')


@pytest.mark.parametrize('permitted',[False,True])
def test_station_capture_calls_native_preview_only_in_an_allowed_project_phase(tmp_path,permitted):
    from homebrain.lab.service import Lab
    from homebrain.lab.project_dispatch import dispatch
    from homebrain.lab.contracts import ActionRequest
    lab=Lab({'runtime':str(tmp_path)})
    project={'session_id':'station-setup','revision':1,'project_state':{},'permitted_actions':['capture_station'] if permitted else []}
    lab.journal.save_session(project)
    lab.snapshot=AsyncMock(return_value={**project,'permitted_actions':[]})
    lab.studio=SimpleNamespace(setup_preview=AsyncMock())
    lab.project_control=AsyncMock()
    lab.swarm=SimpleNamespace(call=AsyncMock(return_value={'operation_id':'peer-fixture','native_acknowledgement':{}}))
    request=ActionRequest(action='capture_station',project_id='smart-swarm',session_id='station-setup',
                          target_id='station-setup',expected_revision=1,idempotency_key='camera-setup-fixture')
    if permitted:
        asyncio.run(dispatch(lab,'fixture',request));lab.studio.setup_preview.assert_awaited_once()
        lab.swarm.call.assert_awaited_once()
    else:
        with pytest.raises(PermissionError,match='unavailable'):asyncio.run(dispatch(lab,'fixture',request))
        lab.studio.setup_preview.assert_not_called();lab.swarm.call.assert_not_called()
