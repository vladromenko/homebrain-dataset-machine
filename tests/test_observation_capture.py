"""A lost native reader acknowledgement must not start a duplicate capture."""
import asyncio
from types import SimpleNamespace
from homebrain.lab.capture import Capture, start
from homebrain.lab.journal import Journal


def test_unknown_capture_is_durable_and_duplicate_never_repeats(tmp_path):
    calls=[]
    async def request(*args):
        calls.append(args)
        raise OSError('Acknowledgement lost after native acceptance')
    lab=SimpleNamespace(config={},journal=Journal(tmp_path/'lab.sqlite'),native=SimpleNamespace(request=request))
    body=Capture(seconds=15,idempotency_key='same-capture')
    async def exercise():
        lock=asyncio.Lock()
        return await start(lab,body,lock),await start(lab,body,lock)
    first,second=asyncio.run(exercise())
    assert first==second and first['status']=='unknown' and len(calls)==1


def test_sim_capture_requires_matching_live_source_before_any_native_intent(tmp_path):
    calls=[];context={'kind':'shared','world_id':'a'*32,'timeline_id':'b'*32}
    async def request(*args):calls.append(args);return {'id':'c'*32}
    lab=SimpleNamespace(config={},journal=Journal(tmp_path/'lab.sqlite'),native=SimpleNamespace(request=request),
        rviz=SimpleNamespace(status=lambda:{'active':False,'state':'closed'}))
    body=Capture(seconds=15,actor='codex_agent',simulation=context,idempotency_key='sim-capture-source')
    result=asyncio.run(start(lab,body,asyncio.Lock()))
    assert result['status']=='rejected' and 'Open RViz' in result['message'] and not calls
    assert lab.journal.profile('observation-capture:'+body.idempotency_key) is None


def test_sim_unknown_capture_reconciles_after_source_closed_without_a_second_start(tmp_path):
    import pytest
    from fastapi import HTTPException
    calls=[];context={'kind':'shared','world_id':'a'*32,'timeline_id':'b'*32}
    state={'active':True,'state':'running','domain':'SIM','simulation':context}
    async def request(*args):calls.append(args);raise OSError('Native acknowledgement lost')
    lab=SimpleNamespace(config={},journal=Journal(tmp_path/'lab.sqlite'),native=SimpleNamespace(request=request),rviz=SimpleNamespace(status=lambda:state))
    body=Capture(seconds=15,actor='codex_agent',simulation=context,idempotency_key='sim-capture-retry')
    first=asyncio.run(start(lab,body,asyncio.Lock()));state.update(active=False,state='closed')
    second=asyncio.run(start(lab,body,asyncio.Lock()));assert first==second and len(calls)==1
    assert calls[0][2]['simulation']==context and calls[0][2]['actor']=='codex_agent'
    changed=body.model_copy(update={'seconds':30})
    with pytest.raises(HTTPException):asyncio.run(start(lab,changed,asyncio.Lock()))
