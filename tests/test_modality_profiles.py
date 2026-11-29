"""Only current attended workload measurements grant inference alongside native activity."""
import asyncio
from types import SimpleNamespace
import pytest
from homebrain.lab import modality_profiles as profiles
from homebrain.lab.workload import inspect


def lab(qualification=None):
    return SimpleNamespace(config={'min_available_gb':8,'model':'bounded-fixture'},
        journal=SimpleNamespace(profile=lambda name:qualification if name=='modality_qualifications' else None,unresolved=lambda:[]))


def measured(configuration,status='qualified_native_recording'):
    return {'status':status,'source':'attended_native','native_configuration_sha256':configuration,'comparison_sha256':'a'*64}


def test_current_boot_model_camera_and_input_mode_are_part_of_permission(monkeypatch):
    studio={'teleoperation':{'input_mode':'leader'},'preview':{'cameras':{'top':{'stream':{'device':'stable-top','width':640}}}}}
    config={'model':'candidate-a','min_available_gb':8}
    original=profiles.identity(studio,{}, {'studio':True},config)
    fixture=lab({'vision':measured(original)})
    assert profiles.permissions(fixture,'Recording',original,11)['vision']
    studio['teleoperation']['input_mode']='manual'
    assert not profiles.permissions(fixture,'Recording',profiles.identity(studio,{}, {'studio':True},config),11)['vision']
    studio['teleoperation']['input_mode']='leader'
    monkeypatch.setattr(profiles,'BOOT_ID','different-fixture-boot')
    assert profiles.identity(studio,{}, {'studio':True},config)!=original
    assert profiles.identity(studio,{}, {'studio':True},{**config,'model':'candidate-b'})!=original


def test_manual_and_recording_qualifications_are_separate_and_memory_stays_reserved():
    configuration='b'*64
    fixture=lab({'vision':measured(configuration),'text':measured(configuration,'qualified_native_manual_control')})
    record=profiles.permissions(fixture,'Recording',configuration,11)
    manual=profiles.permissions(fixture,'Manual control',configuration,11)
    assert record['vision'] and not record['text']
    assert manual['text'] and not manual['vision']
    assert all(not profiles.permissions(fixture,'Training',configuration,20)[name] for name in ('text','vision','asr','tts'))
    limited=profiles.permissions(fixture,'Recording',configuration,7.9)
    assert not limited['vision'] and limited['typed_facts'] and limited['scoped_memory']
    fixture.journal.profile=lambda name:{'vision':{**measured(configuration),'source':'fixture'}}
    assert not profiles.permissions(fixture,'Recording',configuration,20)['vision']


@pytest.mark.parametrize('recording,control,expected',[(False,True,'Manual control'),(True,True,'Recording'),(False,False,'Idle')])
def test_workload_distinguishes_manual_control_from_native_writing(monkeypatch,recording,control,expected):
    fixture=lab()
    async def request(owner,path):
        if owner=='studio':return {'recording':{'active':recording},'teleoperation':{'active':control},'jobs':[]}
        return {'armed':False,'session':{},'recording':{},'compute_job':{'state':'completed'}}
    fixture.native=SimpleNamespace(request=request)
    monkeypatch.setattr('homebrain.lab.workload.psutil.virtual_memory',lambda:SimpleNamespace(available=12*2**30))
    result=asyncio.run(inspect(fixture))
    assert result['profile']==expected
    assert result['inference_permitted']==(expected=='Idle')


def test_unavailable_native_state_defers_inference_but_preserves_facts(monkeypatch):
    fixture=lab()
    async def request(owner,path):
        if owner=='explorer':raise OSError('fixture service disconnected')
        return {'recording':{},'teleoperation':{},'jobs':[]}
    fixture.native=SimpleNamespace(request=request)
    monkeypatch.setattr('homebrain.lab.workload.psutil.virtual_memory',lambda:SimpleNamespace(available=12*2**30))
    result=asyncio.run(inspect(fixture))
    assert result['profile']=='Native unavailable' and not result['inference_permitted']
    assert result['modalities']['typed_facts'] and len(result['native_readback_errors'])==3
