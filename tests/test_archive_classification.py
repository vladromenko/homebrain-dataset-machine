from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
from fastapi import FastAPI,APIRouter
from fastapi.testclient import TestClient
import pytest
from homebrain.lab.catalog_api import install


@pytest.mark.parametrize('protocol,task',[('technical_hardware_check','so101-technical-hardware-check'),('standard','so101-placement')])
def test_archive_inspection_preserves_technical_purpose(protocol,task):
    native=SimpleNamespace(request=AsyncMock(return_value=[{'id':'ep_check','metadata':{'recording_protocol':protocol}}]))
    lab=SimpleNamespace(native=native,journal=Mock(),remember_selection=Mock())
    api=APIRouter();install(api,lab);app=FastAPI();app.include_router(api)
    result=TestClient(app).post('/api/lab/v1/inspect',json={'dataset_id':'ds_0123456789abcdef','episode_id':'ep_check'})
    assert result.status_code==200
    assert result.json()['task_id']==task and result.json()['permitted_actions']==[]
    assert result.json()['project_state']['archive_inspection'] is True
