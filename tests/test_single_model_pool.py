"""Only mocked owned processes run; native commands, inference and model downloads are forbidden."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homebrain import model_pool
from homebrain.governor import Governor
from homebrain.perception import Perception


@pytest.fixture
def pool_fixture(tmp_path,monkeypatch):
    binary=tmp_path/'llama-server';binary.write_bytes(b'CPU runtime fixture');binary.chmod(0o700)
    weights=tmp_path/'model.gguf';weights.write_bytes(b'existing weights fixture')
    args=[str(binary),'-m',str(weights)]
    config={'runtime':str(tmp_path),'work':str(tmp_path),'min_available_gb':8,'gpu_layers':0,
            'model_start_headroom_gib':1,'model':'fixture','threads':2,'model_port':8091,'context':2048}
    active={'model'};calls=[]
    def identity(path):return object() if path.stem in active else None
    def stop(config,name):calls.append(('stop',name));active.discard(name)
    def start(name,args,config):
        assert not active,'Resident text and vision models must never overlap'
        calls.append(('start',name));active.add(name)
    monkeypatch.setattr(model_pool,'identity',identity)
    monkeypatch.setattr(model_pool,'start',start)
    monkeypatch.setattr(model_pool,'stop',stop)
    monkeypatch.setattr(model_pool.psutil,'virtual_memory',lambda:SimpleNamespace(available=12*2**30))
    pool=model_pool.shared(config)
    pool.guard=AsyncMock(return_value=load())
    return SimpleNamespace(pool=pool,config=config,args=args,active=active,calls=calls)


def load(active=False):
    return {'profile':'Recording' if active else 'Idle','inference_permitted':not active,
            'modalities':{'text':not active,'vision':not active},'qualification':'fixture only','available_gib':12}


def test_text_and_vision_switch_exclusively_and_text_waits_for_the_vision_owner(pool_fixture):
    f=pool_fixture
    async def exercise():
        token=await f.pool.begin_vision(f.config,f.args)
        assert f.active=={'perception'}
        assert not await f.pool.text(f.config,f.args)
        await f.pool.finish_vision(token)
        assert await f.pool.text(f.config,f.args)
    asyncio.run(exercise())
    assert f.calls==[('stop','model'),('start','perception'),('stop','perception'),('start','model')]


def test_failed_text_release_and_low_memory_never_admit_a_second_resident(pool_fixture,monkeypatch):
    f=pool_fixture
    monkeypatch.setattr(model_pool,'stop',lambda *args:None)
    with pytest.raises(PermissionError,match='still releasing'):
        asyncio.run(f.pool.begin_vision(f.config,f.args))
    assert f.active=={'model'} and f.pool.vision_token is None
    f.active.clear()
    monkeypatch.setattr(model_pool.psutil,'virtual_memory',lambda:SimpleNamespace(available=int(7.9*2**30)))
    with pytest.raises(PermissionError,match='reservation remains protected'):
        asyncio.run(f.pool.begin_vision(f.config,f.args))
    assert not f.active and f.config['min_available_gb']==8


def test_missing_weights_does_not_unload_the_working_text_model(pool_fixture):
    f=pool_fixture;Path(f.args[2]).unlink()
    with pytest.raises(OSError,match='weights are unavailable'):
        asyncio.run(f.pool.begin_vision(f.config,f.args))
    assert f.active=={'model'} and f.calls==[]


def test_external_recording_stops_perception_without_waiting_for_its_inference_response(pool_fixture,monkeypatch):
    f=pool_fixture
    store=SimpleNamespace(put=lambda *args:None,audit=lambda *args:None)
    governor=Governor(f.config,None,store)
    governor.workload=AsyncMock(return_value=load())
    governor.pool.guard=governor.workload
    perception=Perception(f.config)
    monkeypatch.setattr('homebrain.perception.model_args',lambda config:f.args)
    projector=Path(f.config['work'])/'models/smolvlm/mmproj.gguf';projector.parent.mkdir(parents=True);projector.write_bytes(b'cached projector')
    vision=SimpleNamespace(status=lambda:{'state':'Ready'},scene=SimpleNamespace(state={'quality':{}}))
    async def exercise():
        entered,release=asyncio.Event(),asyncio.Event()
        async def query(*args):entered.set();await release.wait();return 'Technical mocked response'
        perception.query=query
        request=asyncio.create_task(perception.describe(vision,'Describe'))
        await entered.wait()
        governor.workload.return_value=load(True)
        await asyncio.wait_for(governor.observe(),.5)
        assert not f.active and not request.done()
        release.set();await request
    asyncio.run(exercise())
    assert ('stop','perception') in f.calls and f.pool.vision_token is None


def test_governor_does_not_restart_text_during_vision_and_rechecks_native_admission(pool_fixture,monkeypatch):
    f=pool_fixture
    governor=Governor(f.config,None,SimpleNamespace(put=lambda *args:None,audit=lambda *args:None))
    governor.workload=AsyncMock(return_value=load());governor.pool.guard=governor.workload
    monkeypatch.setattr('homebrain.governor.model_args',lambda config:f.args)
    async def exercise():
        token=await f.pool.begin_vision(f.config,f.args)
        await governor.observe()
        assert f.active=={'perception'} and ('start','model') not in f.calls
        await f.pool.finish_vision(token)
        governor.workload.return_value=load(True)
        with pytest.raises(PermissionError,match='yielding'):
            await f.pool.begin_vision(f.config,f.args)
        assert not f.active
    asyncio.run(exercise())
