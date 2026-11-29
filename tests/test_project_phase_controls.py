"""Typed scientific phases fence native control before any side effect."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.service import Lab
from homebrain.lab.project_dispatch import dispatch
from homebrain.lab.contracts import ActionRequest


def test_mobile_evidence_phase_cannot_enable_native_control(tmp_path):
    lab=Lab({'runtime':str(tmp_path)})
    lab.snapshot=AsyncMock(return_value={'session_id':'story','robot_id':'tank','revision':1,
        'project_state':{'operator':{'phase_authority':{'control_target':None}}}})
    lab.project_control=AsyncMock()
    request=ActionRequest(action='enable_control',project_id='smart-swarm',session_id='story',
                          expected_revision=1,idempotency_key='fixed-observation-fixture')
    with pytest.raises(PermissionError,match='fixed observation'):
        asyncio.run(dispatch(lab,'fixture-op',request))
    lab.project_control.assert_not_called()
