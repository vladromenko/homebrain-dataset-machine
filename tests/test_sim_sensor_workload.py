"""A SIM MCAP writer never impersonates physical admission or enables inference."""
import asyncio
from types import SimpleNamespace
from homebrain.lab.workload import inspect,simulation_capture,activity


def test_only_exact_native_sim_capture_kind_gets_simulation_scope():
    fleet={'active':'a'*32,'records':[{'id':'a'*32,'domain':'SIM','kind':'diagnostic_sim_rosbag'}]}
    assert simulation_capture(fleet)
    assert not activity({}, {}, {}, fleet)['fleet']
    fleet['records'][0]['kind']='diagnostic_rosbag'
    assert not simulation_capture(fleet) and activity({}, {}, {}, fleet)['fleet']
    fleet['records']=[]
    assert not simulation_capture(fleet) and activity({}, {}, {}, fleet)['fleet']


def test_native_sim_sensor_recording_preserves_physical_idle_but_pauses_inference(tmp_path,monkeypatch):
    async def request(service,path):
        if service=='studio':return {'recording':{},'teleoperation':{},'jobs':[]}
        if path=='/api/fleet/captures':return {'active':'a'*32,'records':[{'id':'a'*32,'domain':'SIM','kind':'diagnostic_sim_rosbag'}]}
        return {'armed':False,'session':{'thread_active':False},'recording':{'thread_active':False}}
    lab=SimpleNamespace(config={'runtime':str(tmp_path),'min_available_gb':8},native=SimpleNamespace(request=request),
        journal=SimpleNamespace(profile=lambda _:None,unresolved=lambda:[]))
    monkeypatch.setattr('homebrain.lab.workload.psutil.virtual_memory',lambda:SimpleNamespace(available=16*2**30))
    result=asyncio.run(inspect(lab))
    assert result['profile']=='Idle' and result['simulation_sensor_recording']
    assert not result['inference_permitted'] and not any(result['modalities'][key] for key in ('text','vision','asr','tts','indexing'))
    assert result['modalities']['typed_facts'] and result['modalities']['scoped_memory']
    assert result['reservation_gib']==8
