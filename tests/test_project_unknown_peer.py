"""Common recovery calls peer receipt reconciliation rather than replaying native Start."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.lab.project_recovery import reconcile_peer


@pytest.mark.parametrize('retained',[True,False])
def test_peer_unknown_is_reconciled_by_identifier_only(retained):
    pending={'pending_work':[{'operation_id':'persisted-start','status':'unknown'}]}
    final={'pending_work':[]} if retained else pending
    calls=[]
    async def peer(method,arguments):
        calls.append((method,arguments))
        return final if method=='snapshot' and len(calls)>1 else pending
    lab=SimpleNamespace(swarm=SimpleNamespace(call=peer))
    if retained:
        assert asyncio.run(reconcile_peer(lab,{'task_id':'component-pilot-1'}))==final
    else:
        with pytest.raises(PermissionError,match='Start was not repeated'):
            asyncio.run(reconcile_peer(lab,{'task_id':'component-pilot-1'}))
    assert [name for name,_ in calls]==['snapshot','reconcile','snapshot']
    assert calls[1][1]=={'identifier':'persisted-start'}
