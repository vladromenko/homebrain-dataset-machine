"""Asynchronous station confirmation cannot clear a newer camera revision."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.contracts import ActionRequest
from homebrain.lab.service import Lab
from homebrain.lab.project_effects import bind,terminal
from homebrain.lab.recovery import project_operations


def request(action,key):
    return ActionRequest(action=action,project_id='smart-swarm',session_id='station-setup',
        expected_revision=1,idempotency_key=key,arguments={'framing_receipt_sha256':'a'*64})


@pytest.mark.parametrize('new_change',[False,True])
def test_pending_confirmation_effect_uses_bound_capture_and_exact_geometry(tmp_path,new_change):
    lab=Lab({'runtime':str(tmp_path)})
    geometry={'revision':3,'change_id':'first','requires_recheck':True}
    lab.journal.profile('camera_geometry',geometry)
    capture=request('capture_station','capture-fixture');row,_=lab.journal.intent(capture);bind(lab,row['id'],capture)
    result=lab.result(row['id'],'accepted',1,acknowledgement={'sha256':'a'*64,'views':{'source':'synthetic_test'}})
    terminal(lab,row['id'],capture,result);lab.journal.complete(row['id'],result)
    confirm=request('confirm_station','confirm-fixture');row,_=lab.journal.intent(confirm);bind(lab,row['id'],confirm)
    lab.journal.complete(row['id'],lab.result(row['id'],'pending',1,acknowledgement={'project_operation_id':'peer-fixture'}))
    if new_change:lab.journal.profile('camera_geometry',{**geometry,'change_id':'newer'})
    accepted=lab.result('peer-fixture','accepted',1,acknowledgement={})
    lab.swarm=SimpleNamespace(call=AsyncMock(return_value=accepted))
    asyncio.run(project_operations(lab,{'session_id':'station-setup'}))
    assert lab.journal.profile('camera_geometry')['requires_recheck'] is new_change
    lab.journal.profile('camera_geometry',{**geometry,'change_id':'later','requires_recheck':True})
    terminal(lab,row['id'],confirm,accepted)
    assert lab.journal.profile('camera_geometry')['requires_recheck'] is True


def test_framing_review_cannot_acknowledge_a_new_view(tmp_path):
    from homebrain.lab.transitions import review_viewpoint
    lab=Lab({'runtime':str(tmp_path)})
    lab.journal.profile('camera_geometry',{'revision':3,'change_id':'new','requires_recheck':True})
    lab.vision=SimpleNamespace(status=lambda:{'state':'Ready','scene':{'quality':{'dark':False}}})
    with pytest.raises(ValueError,match='overview changed'):
        asyncio.run(review_viewpoint(lab,{'receipts':[]},{'framing_checked':True,'geometry':{'revision':3,'change_id':'old'}}))
    assert lab.journal.profile('camera_geometry')['requires_recheck']
