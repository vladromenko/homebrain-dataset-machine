"""Saved technical fixtures only; these tests never call native services or model runtimes."""
import json
import socket
from pathlib import Path
import pytest
from evaluation import recording_load as load


@pytest.fixture(autouse=True)
def no_outbound(monkeypatch):
    monkeypatch.setattr(socket.socket,'connect',lambda *args:pytest.fail('Outbound access is blocked'))


def native_rows():
    records = []
    for index,offset in enumerate((0,33_000_000,99_000_000)):
        stamp = 1_000_000_000+offset
        cameras = {name:{'timestamp_ns':stamp-age,'reused':index==1,'dropped_since_previous':int(index==2)}
                   for name,age in (('wrist',2_000_000),('top',3_000_000))}
        records.append({'schema_version':'so101-raw-v1','observation_timestamp_ns':stamp,
            'state_timestamp_ns':stamp,'action_timestamp_ns':stamp+5_000_000,'cameras':cameras})
    return records


def episode(tmp_path,name='episode',source='synthetic_test'):
    root=tmp_path/name;root.mkdir()
    frames=root/'frames.jsonl'
    frames.write_text(''.join(json.dumps(row)+'\n' for row in native_rows()))
    metadata={'schema_version':'so101-raw-v1','source':source,'test_only':source=='synthetic_test',
              'status':'complete','input_mode':'manual','fps_requested':30,'cameras':['wrist','top'],
              'frames_sha256':load.digest(frames),'calibration':{'files':{'follower':{'sha256':'calibrated-follower'}}}}
    (root/'episode.json').write_text(json.dumps(metadata))
    return root


def test_native_saved_timing_has_real_gaps_skew_and_transmitted_action_delay(tmp_path):
    root=episode(tmp_path)
    before={path.name:path.read_bytes() for path in root.iterdir()}
    report=load.inspect_recording(root)
    assert report['raw_frame_hash_matches']
    assert report['timing']['capture_gap_count']==1
    assert report['timing']['frame_period_ms']['max']==66.
    assert report['timing']['action_state_delay_ms']['p95']==5.
    assert report['cameras']['camera_skew_ms']['max']==1.
    assert report['cameras']['camera_age_ms']['top']['max']==3.
    assert report['cameras']['native_reused_frames']=={'wrist':1,'top':1}
    assert report['cameras']['native_dropped_frames']=={'wrist':1,'top':1}
    assert report['identity']['scope']=='fixture_or_simulation'
    assert before=={path.name:path.read_bytes() for path in root.iterdir()}


def test_missing_and_cross_clock_metrics_remain_unknown():
    frame={'observation_timestamp_ns':1_000_000,'action_available_ns':2_000_000,
           'cameras':{'front':{'timestamp_ns':900_000,'source_clock':'tank_ros_time'}}}
    timing=load.frame_timing([frame],None,1.5)
    assert timing['capture_gap_count'] is None
    assert timing['action_state_delay_ms']['status']=='unknown'
    assert timing['missing_action_state_pairs']==1
    camera=load.camera_timing([frame])
    assert camera['camera_skew_ms']['status']=='unknown'
    assert camera['camera_age_ms']=={}
    assert camera['native_reused_frames'] is None
    assert load.summary([None,True,float('nan'),-1])['status']=='unknown'


def test_backlog_memory_floor_and_stop_readbacks_do_not_prove_physical_stop():
    samples=[{'memory_available_bytes':memory,'native':{'hardware_stop_generation':generation,
        'recording':{'writer_queue':queue,'stop_errors':[],'hardware_stop_state':'devices_closed'},
        'physical_stop_confirmed':False,'teleoperation':None}}
        for memory,generation,queue in ((9*1024**3,2,1),(7*1024**3,3,4))]
    report=load.status_timing(samples)
    assert report['memory_floor_maintained'] is False and report['writer_backlog']['max']==4
    assert report['stop_generation_changes']==1 and report['native_stop_errors']==[[],[]]
    assert report['physical_stop_confirmed_readbacks']==[False,False]
    assert report['watchdog_readbacks'] is None
    assert report['physical_stop_achievement'].startswith('unknown')
    assert load.status_timing([{'native':{}}])['memory_floor_maintained'] is None


def test_comparison_retains_unknowns_identity_mismatches_and_validation_receipts(tmp_path):
    baseline,candidate=episode(tmp_path,'baseline'),episode(tmp_path,'candidate')
    metadata=json.loads((candidate/'episode.json').read_text());metadata['input_mode']='leader'
    (candidate/'episode.json').write_text(json.dumps(metadata))
    validation=tmp_path/'validation.json';validation.write_text('{"software_only":true,"finalized":false}')
    first=load.inspect_recording(baseline)
    second=load.inspect_recording(candidate,validation=validation)
    report=load.compare(first,second)
    assert report['qualification_granted'] is False and report['qualification_state_written'] is False
    assert 'input_modes' in report['mismatched_identity_fields']
    assert 'boot_ids' in report['unknown_identity_fields']
    assert second['native_validation']['sha256']==load.digest(validation)
    assert second['native_validation']['receipt']['finalized'] is False


def test_sampler_refuses_unknown_or_other_recording_before_writing(tmp_path,monkeypatch):
    monkeypatch.setattr(load,'fetch_status',lambda owner:{'recording':{'active':True,'state':'recording','session_id':'other'}})
    with pytest.raises(ValueError,match='exact explicitly started'):
        load.sample_recording('studio','selected',tmp_path/'samples.jsonl')
    assert not (tmp_path/'samples.jsonl').exists()
    with pytest.raises(ValueError):
        load.sample_recording('arbitrary-remote','selected',tmp_path/'samples.jsonl')
    monkeypatch.setattr(load,'fetch_status',lambda owner:{'recording':{'state':'recording','session_id':'selected'}})
    with pytest.raises(ValueError,match='exact explicitly started'):
        load.sample_recording('studio','selected',tmp_path/'samples.jsonl')


def test_sampler_only_reads_existing_status_memory_and_retains_final_state(tmp_path,monkeypatch):
    states=iter([{'hardware_stop_generation':4,'recording':{'active':True,'state':'recording','session_id':'selected','writer_queue':2}},
                 {'hardware_stop_generation':5,'recording':{'active':False,'state':'stopped','session_id':'selected','stop_errors':[]}}])
    calls=[]
    def status(owner):
        calls.append(owner)
        return next(states)
    clock=[0.]
    monkeypatch.setattr(load,'fetch_status',status)
    monkeypatch.setattr(load,'available_memory',lambda:9*1024**3)
    monkeypatch.setattr(load.time,'monotonic',lambda:clock[0])
    monkeypatch.setattr(load.time,'sleep',lambda interval:clock.__setitem__(0,clock[0]+interval))
    result=load.sample_recording('studio','selected',tmp_path/'status.jsonl',seconds=5,interval=1,configuration='a'*64)
    saved=load.rows(tmp_path/'status.jsonl')
    assert calls==['studio','studio'] and result['samples']==2
    assert saved[-1]['native']['recording']['state']=='stopped'
    assert saved[-1]['memory_available_bytes']==9*1024**3
    assert not result['qualification_granted']
    with pytest.raises(FileExistsError):
        load.sample_recording('studio','selected',tmp_path/'status.jsonl')


def test_fetch_uses_fixed_get_endpoint_without_redirects(monkeypatch):
    import httpx
    calls=[]
    class Client:
        def __init__(self,**options):
            assert options['follow_redirects'] is False and options['trust_env'] is False
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,url):
            calls.append(url)
            return httpx.Response(200,json={'recording':{}},request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx,'Client',Client)
    assert load.fetch_status('studio')=={'recording':{}}
    assert calls==['http://127.0.0.1:8020/api/lab/status']


def test_explorer_original_sidecar_keeps_unmeasured_send_latency_unknown(tmp_path):
    root=tmp_path/'explorer';root.mkdir()
    (root/'provenance.json').write_text(json.dumps({'domain':'fixture','synthetic':True,
        'profile':{'fps':20},'code_version':'native-fixture-revision','source_snapshot':{'sha256':'source-hash'}}))
    (root/'research.jsonl').write_text(json.dumps({'observation_timestamp_ns':1_000_000,
        'action_send_end_ns':None,'action_available_ns':2_000_000,'robot_id':'tank'})+'\n')
    report=load.inspect_recording(root)
    assert report['identity']['native_source_revision']=='native-fixture-revision'
    assert report['identity']['scope']=='fixture_or_simulation'
    assert report['identity']['robot_id']=='tank'
    assert report['timing']['action_state_delay_ms']['status']=='unknown'
    assert report['cameras']['camera_skew_ms']['status']=='unknown'


def test_multiple_boots_never_match_as_one_current_configuration(tmp_path):
    root=episode(tmp_path)
    status=tmp_path/'status.jsonl'
    status.write_text(''.join(json.dumps({'scope':'fixture','host_boot_id':boot,'native':{}})+'\n' for boot in ('old','current')))
    report=load.inspect_recording(root,status=status)
    compared=load.compare(report,report)
    assert report['identity']['boot_ids']==['current','old']
    assert 'boot_ids' in compared['conflicting_identity_fields']
    assert 'boot_ids' not in compared['matching_identity_fields']
    assert not compared['qualification_granted']
