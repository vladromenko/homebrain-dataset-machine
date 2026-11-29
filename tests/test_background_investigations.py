"""Nonphysical blocking work proves acknowledgement, cancellation and durable results."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain.store import Store
from homebrain.agent_runtime.background import Investigations,manager
from homebrain.agent_runtime.runtime import Runtime


def test_slow_inquiry_does_not_block_status_or_local_voice_and_can_be_cancelled(tmp_path):
    from homebrain.local_voice import LocalVoice
    runtime = Runtime({'runtime':str(tmp_path)},Store(str(tmp_path/'state.sqlite')),None,'fixture')
    async def exercise():
        entered = asyncio.Event();hold = asyncio.Event()
        async def slow(*args):
            yield {'type':'tool','tool':'nonphysical source check','state':'running'}
            entered.set();await hold.wait()
        runtime.investigate = slow
        voice = LocalVoice(None,None,runtime,runtime.store,None);voice.play = AsyncMock()
        await asyncio.wait_for(voice.respond('Inspect the approved source implementation.'),1)
        await entered.wait()
        voice.play.assert_awaited_once();assert 'background' in voice.play.call_args.args[0]
        facts = [event async for event in runtime.answer('What next?','operator',None)]
        assert 'Robots' in facts[0]['text']
        job = manager(runtime).rows()[0];task = manager(runtime).tasks[job['id']]
        manager(runtime).cancel(job['id']);await task
        assert manager(runtime).get(job['id'])['state']=='cancelled'
        await runtime.close()
    asyncio.run(exercise())


def test_completion_and_evidence_survive_restart_without_resuming_interrupted_work(tmp_path):
    runtime = Runtime({},Store(str(tmp_path/'state.sqlite')),None,'fixture')
    async def complete(*args):
        yield {'type':'answer','text':'The approved source explains this procedure.'}
        yield {'type':'sources','sources':[{'tool':'read','result':{'path':'fixture.py','revision':'fixture-only'}}]}
    runtime.investigate = complete
    async def exercise():
        events = [event async for event in runtime.answer('Inspect the approved source.','operator',None)]
        identifier = events[0]['investigation_id']
        await manager(runtime).tasks[identifier]
        return identifier
    identifier = asyncio.run(exercise())
    restarted = Investigations(Runtime({},Store(runtime.store.path),None,'fixture'))
    job = restarted.get(identifier)
    assert job['state']=='completed' and job['result']['sources'][0]['result']['revision']=='fixture-only'
    assert job['scope']['policy_input'] is False
    restarted.update(identifier,state='running')
    recovered = Investigations(Runtime({},Store(runtime.store.path),None,'fixture'))
    assert recovered.get(identifier)['state']=='interrupted' and not recovered.tasks


def test_background_coordinator_cannot_dispatch_even_an_explicit_motor_intent():
    from homebrain.agent_runtime.tools import operation
    action = AsyncMock(side_effect=AssertionError('No operation may be dispatched'))
    runtime = SimpleNamespace(lab=SimpleNamespace(action=action))
    with pytest.raises(PermissionError):
        asyncio.run(operation(runtime,{'role':'coordinator','background_job':True,'text':'Start recording'},
                              {'session_id':'fixture'},'start_recording','fixture'))
    action.assert_not_called()
