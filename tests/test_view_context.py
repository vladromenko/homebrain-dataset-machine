"""Informational views cannot transfer native ownership or substitute another image."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import cv2
import numpy as np
import pytest
from homebrain.lab.contracts import ViewContext
from homebrain.lab.view_context import Frames,resolve
from homebrain.store import Store


def test_pairing_namespace_and_other_camera_frame_are_rejected_without_native_access():
    lab = SimpleNamespace(operator_frames=Frames())
    reference = lab.operator_frames.remember('so101','top',b'fixture',{'age_ms':10})
    async def exercise():
        with pytest.raises(ValueError):await resolve(lab,ViewContext(robot_id='tank',camera_role='top',route='Robots'))
        with pytest.raises(ValueError):await resolve(lab,ViewContext(robot_id='tank',camera_role='front',route='Simulation'))
        with pytest.raises(ValueError):await resolve(lab,ViewContext(robot_id='so101',camera_role='top',route='Simulation',domain='simulation',project_id='demonstrations',task_id='so101-placement'))
        with pytest.raises(PermissionError):await resolve(lab,ViewContext(robot_id='tank',camera_role='front',route='Robots',frame_ref=reference))
        context = await resolve(lab,ViewContext(robot_id='tank',camera_role='front',route='Robots'))
        assert context['robot_id']=='tank' and context['frame_state']=='unknown'
    asyncio.run(exercise())


def test_scene_uses_displayed_keyframe_without_text_model_while_availability_does_not_interpret(tmp_path,monkeypatch):
    from homebrain.agent_runtime.runtime import Runtime
    from homebrain.agent_runtime.background import manager
    content = cv2.imencode('.jpg',np.full((80,120,3),180,np.uint8))[1].tobytes()
    lab = SimpleNamespace(native=None,operator_frames=Frames())
    runtime = Runtime({},Store(str(tmp_path/'state.sqlite')),lab,'fixture')
    runtime.run = AsyncMock(side_effect=AssertionError('No text-model detour'))
    runtime.perception = SimpleNamespace(describe=AsyncMock(return_value='Synthetic visual description; not a hardware result.'))
    async def load(lab):return {'profile':'Idle','available_gib':12,'reservation_gib':8}
    monkeypatch.setattr('homebrain.lab.workload.inspect',load)
    calls = []
    async def source(native,robot,role):
        calls.append((robot,role));return content,'image/jpeg',{'age_ms':10,'sequence':7,'robot':robot,'role':role}
    monkeypatch.setattr('homebrain.native_adapters.camera.frame',source)
    async def exercise():
        reference = lab.operator_frames.remember('so101','wrist',content,{'age_ms':10,'sequence':7})
        view = {'robot_id':'so101','camera_role':'wrist','domain':'physical','frame_ref':reference,'route':'Robots'}
        status = [event async for event in runtime.answer('Is this camera available?','operator',None,view)]
        assert status[0]['type']=='answer' and 'investigation_id' not in status[0]
        runtime.perception.describe.assert_not_called()
        response = [event async for event in runtime.answer('What does this robot see?','operator',None,view)]
        identifier = response[0]['investigation_id'];await manager(runtime).tasks[identifier]
        job = manager(runtime).get(identifier)
        assert job['result']['sources'][0]['result']['frame_ref']==reference
        assert job['result']['performance']['route']=='bound_keyframe_vision'
        runtime.perception.describe.assert_awaited_once();runtime.run.assert_not_called()
    asyncio.run(exercise())
    assert calls==[('so101','wrist')]


def test_keyframe_cache_is_bounded_and_retains_actual_bytes_hash_and_age():
    cache = Frames()
    old = cache.remember('tank','front',b'old',{'age_ms':100})
    for index in range(20):cache.remember('tank','front',str(index).encode(),{'age_ms':20})
    assert len(cache.frames)==16 and cache.get(old,'tank','front') is None
    identifier = cache.remember('so101','wrist',b'actual-fixture-pixels',{'age_ms':15})
    value = cache.get(identifier,'so101','wrist')
    assert value['content']==b'actual-fixture-pixels' and len(value['sha256'])==64 and value['age_ms']>=15


def test_viewed_device_note_does_not_attach_to_an_older_recording_target(tmp_path):
    from homebrain.agent_runtime.notes import execute
    from homebrain.memory_context import retrieve
    async def snapshot(identifier):return {'project_id':'demo','task_id':'placement','robot_id':'so101'}
    runtime = SimpleNamespace(store=Store(str(tmp_path/'notes.sqlite')),lab=SimpleNamespace(snapshot=snapshot))
    view = {'robot_id':'tank','project_id':None,'task_id':None,'camera_role':'front','domain':'physical'}
    asyncio.run(execute(runtime,'Remember for this robot: Keep the sensor cable clear.','old-so101',view))
    assert retrieve(runtime.store,device='tank') and not retrieve(runtime.store,device='so101')


def test_simulation_robot_note_cannot_be_retrieved_as_physical_geometry(tmp_path):
    from homebrain.agent_runtime.notes import apply,parse
    from homebrain.memory_context import retrieve
    store = Store(str(tmp_path/'state.sqlite'))
    apply(store,parse('Remember for this robot: Model dynamics are uncalibrated.'),{'robot_id':'so101','domain':'simulation'})
    assert not retrieve(store,device='so101')
    assert retrieve(store,device='simulation/so101')


def test_dark_cached_displayed_frame_never_calls_the_model_or_another_camera(monkeypatch):
    from homebrain.agent_runtime.vision import inspect
    content = cv2.imencode('.jpg',np.zeros((80,120,3),np.uint8))[1].tobytes()
    lab = SimpleNamespace(native=None,operator_frames=Frames())
    reference = lab.operator_frames.remember('tank','front',content,{'age_ms':10,'sequence':7})
    model = AsyncMock();transport = AsyncMock(side_effect=AssertionError('Do not substitute an image'))
    monkeypatch.setattr('homebrain.agent_runtime.vision.frame',transport)
    async def load(lab):return {'profile':'Idle','available_gib':12,'reservation_gib':8}
    monkeypatch.setattr('homebrain.lab.workload.inspect',load)
    runtime = SimpleNamespace(lab=lab,perception=SimpleNamespace(describe=model))
    view = {'robot_id':'tank','camera_role':'front','domain':'physical','frame_ref':reference}
    value = asyncio.run(inspect(runtime,{'robot_id':'tank','role':'front','question':'What is visible?'},view))
    assert value['frame_ref']==reference and value['displayed_frame_used'] and 'lighting' in value['interpretation']
    model.assert_not_called();transport.assert_not_called()


def test_spoken_commands_use_view_target_and_reject_ambiguous_simulation_or_other_recording():
    from homebrain.agent_runtime.commands import execute,stop_targets
    view = {'robot_id':'tank','camera_role':'front','domain':'physical','route':'Robots'}
    assert stop_targets('Stop',{'robot_id':'so101'},view)==['tank']
    assert stop_targets('Stop SO101',None,view)==['so101']
    assert len(stop_targets('Stop all',None,{**view,'domain':'simulation'}))==3
    with pytest.raises(PermissionError):stop_targets('Stop',None,{**view,'domain':'simulation'})
    async def snapshot(identifier):return {'robot_id':'so101'}
    action = AsyncMock(side_effect=AssertionError('No wrong-target dispatch'))
    runtime = SimpleNamespace(lab=SimpleNamespace(snapshot=snapshot,action=action))
    with pytest.raises(PermissionError):asyncio.run(execute(runtime,'Start recording','old-so101',view))
    action.assert_not_called()


def test_slow_old_view_update_cannot_overwrite_a_newer_robot_selection(tmp_path):
    import httpx
    from fastapi import FastAPI
    from homebrain.lab.view_context import install
    async def exercise():
        entered = asyncio.Event();release = asyncio.Event()
        async def peer(method,arguments):
            entered.set();await release.wait();return {'task_id':arguments['target']}
        lab = SimpleNamespace(swarm=SimpleNamespace(registration=lambda:True,call=peer))
        runtime = SimpleNamespace(lab=lab,store=Store(str(tmp_path/'state.sqlite')))
        app = FastAPI();install(app,runtime)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture') as client:
            first = ViewContext(robot_id='so101',camera_role='top',route='Projects',project_id='smart-swarm',
                                task_id='component-pilot-1',viewer_id='a'*32,view_version=1).model_dump()
            old = asyncio.create_task(client.post('/api/lab/v1/view-context',json=first))
            await entered.wait()
            latest = ViewContext(robot_id='tank',camera_role='front',route='Robots',viewer_id='a'*32,view_version=2).model_dump()
            response = await client.post('/api/lab/v1/view-context',json=latest)
            assert response.status_code==200
            release.set();assert (await old).json()['superseded']
            assert runtime.store.state('view_context')['robot_id']=='tank'
    asyncio.run(exercise())


def test_stale_view_heartbeat_does_not_cancel_a_newer_pending_valid_view(tmp_path):
    import httpx
    from fastapi import FastAPI
    from homebrain.lab.view_context import install
    async def exercise():
        entered = asyncio.Event();release = asyncio.Event()
        async def peer(method,arguments):
            entered.set();await release.wait();return {'task_id':arguments['target']}
        runtime = SimpleNamespace(lab=SimpleNamespace(swarm=SimpleNamespace(registration=lambda:True,call=peer)),store=Store(str(tmp_path/'state.sqlite')))
        app = FastAPI();install(app,runtime)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://fixture') as client:
            first = ViewContext(robot_id='tank',camera_role='front',route='Robots',viewer_id='b'*32,view_version=1).model_dump()
            assert (await client.post('/api/lab/v1/view-context',json=first)).status_code==200
            second = {**first,'robot_id':'so101','camera_role':'top','project_id':'smart-swarm','task_id':'component-pilot-1','view_version':2}
            latest = asyncio.create_task(client.post('/api/lab/v1/view-context',json=second));await entered.wait()
            assert (await client.post('/api/lab/v1/view-context',json=first)).json()['superseded']
            release.set();assert (await latest).json()['robot_id']=='so101'
            assert runtime.store.state('view_context')['view_version']==2
    asyncio.run(exercise())
