"""Finalized native chunk boundaries and inert existing-importer dispatch."""
import asyncio
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import pytest
import yaml
from homebrain.lab.replay import Replay,native_sources
from replay_fixtures import CHUNK_0,CHUNK_1,events


def bag(tmp_path,names=('bag_0.mcap','bag_1.mcap')):
    identifier='a'*32;folder=tmp_path/'fleet-captures'/identifier;storage=folder/'bag';storage.mkdir(parents=True)
    (folder/'manifest.json').write_text(json.dumps({'id':identifier,'phase':'complete'}))
    (storage/'metadata.yaml').write_text(yaml.safe_dump({'rosbag2_bagfile_information':{
        'storage_identifier':'mcap','relative_file_paths':list(names)}}))
    for index,name in enumerate(names):(storage/name).write_bytes((CHUNK_0,CHUNK_1)[index%2])
    return identifier,storage


@pytest.fixture
def importer(monkeypatch):
    state=SimpleNamespace(paths=[],events=[],provenance=None,destination=None,recording=SimpleNamespace(flush=Mock()))
    def save(path):state.destination=Path(path);state.destination.write_bytes(b'INERT RRD FIXTURE')
    def log(path,value,**kwargs):state.provenance=json.loads(value)
    def load(paths,*,recording):
        assert recording is state.recording
        paths=[paths] if isinstance(paths,str) else paths
        for path in paths:state.paths.append(Path(path));state.events.extend(events(Path(path)))
    fake=SimpleNamespace(init=Mock(),save=save,log=log,TextDocument=lambda value:value,log_file_from_path=load,
        get_global_data_recording=lambda:state.recording,disconnect=Mock())
    monkeypatch.setitem(sys.modules,'rerun',fake)
    path=Path(__file__).resolve().parents[1]/'homebrain/lab/derive.py'
    spec=importlib.util.spec_from_file_location('inert_derive_fixture',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module,state


def test_all_chunks_import_into_one_recording_with_second_frame_event_and_source_hashes(tmp_path,importer):
    identifier,storage=bag(tmp_path);paths=native_sources(tmp_path,identifier);module,state=importer
    result=module.derive(paths[::-1],tmp_path/'derived.rrd')
    assert state.paths==paths and [path.name for path in paths]==['bag_0.mcap','bag_1.mcap']
    assert state.events==[(1_000_000_000,{'f':1,'e':'A'}),(2_000_000_000,{'f':2,'e':'B'})]
    assert result['source_files']==[{'file':path.name,'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for path in paths]
    assert state.provenance['source_files']==result['source_files'] and not result['training_eligible']
    assert 'source_sha256' not in result and len(result['source_manifest_sha256'])==64


def test_single_file_derive_argument_and_original_digest_remain_compatible(tmp_path,importer):
    identifier,storage=bag(tmp_path,('bag_0.mcap',));module,state=importer;source=native_sources(tmp_path,identifier)[0]
    result=module.derive(source,tmp_path/'single.rrd')
    assert result['source_sha256']==hashlib.sha256(CHUNK_0).hexdigest()
    assert state.paths==[source] and len(state.events)==1


def test_numeric_chunk_order_uses_indices_instead_of_lexical_or_metadata_order(tmp_path):
    identifier,storage=bag(tmp_path,('bag_2.mcap','bag_10.mcap'))
    info={'rosbag2_bagfile_information':{'storage_identifier':'mcap','relative_file_paths':['bag_10.mcap','bag_2.mcap']}}
    (storage/'metadata.yaml').write_text(yaml.safe_dump(info))
    assert [path.name for path in native_sources(tmp_path,identifier)]==['bag_2.mcap','bag_10.mcap']


@pytest.mark.parametrize('kind',['file_symlink','bag_symlink','capture_symlink','metadata_symlink','manifest_symlink',
    'foreign_chunk','missing_chunk','foreign_metadata_path','duplicate_chunk','wrong_capture_id','unfinished_capture'])
def test_foreign_unfinished_and_symlinked_native_artifacts_are_rejected(tmp_path,kind):
    identifier,storage=bag(tmp_path);folder=storage.parent
    if kind=='file_symlink':
        original=storage/'bag_1.mcap';original.unlink();outside=tmp_path/'outside.mcap';outside.write_bytes(CHUNK_1);original.symlink_to(outside)
    elif kind=='bag_symlink':
        original=storage.rename(folder/'foreign-bag');storage.symlink_to(original,target_is_directory=True)
    elif kind=='capture_symlink':
        original=folder.rename(folder.with_name('b'*32));folder.symlink_to(original,target_is_directory=True)
    elif kind in ('metadata_symlink','manifest_symlink'):
        target=storage/'metadata.yaml' if kind=='metadata_symlink' else folder/'manifest.json'
        outside=tmp_path/'outside';outside.write_bytes(target.read_bytes());target.unlink();target.symlink_to(outside)
    elif kind=='foreign_chunk':(storage/'bag_7.mcap').write_bytes(CHUNK_1)
    elif kind=='missing_chunk':(storage/'bag_1.mcap').unlink()
    elif kind in ('foreign_metadata_path','duplicate_chunk'):
        names=['bag_0.mcap','../foreign.mcap'] if kind=='foreign_metadata_path' else ['bag_0.mcap','bag_0.mcap']
        (storage/'metadata.yaml').write_text(yaml.safe_dump({'rosbag2_bagfile_information':{'storage_identifier':'mcap','relative_file_paths':names}}))
    else:(folder/'manifest.json').write_text(json.dumps({'id':'b'*32 if kind=='wrong_capture_id' else identifier,'phase':'recording' if kind=='unfinished_capture' else 'complete'}))
    with pytest.raises(ValueError):native_sources(tmp_path,identifier)


def test_derive_child_rejects_foreign_directory_or_symlink_even_after_parent_check(tmp_path,importer):
    identifier,storage=bag(tmp_path);module,_=importer;outside=tmp_path/'outside';outside.mkdir();foreign=outside/'bag_1.mcap';foreign.write_bytes(CHUNK_1)
    with pytest.raises(ValueError,match='one native'):module.derive([storage/'bag_0.mcap',foreign],tmp_path/'view.rrd')
    link=storage/'linked.mcap';link.symlink_to(storage/'bag_0.mcap')
    with pytest.raises(ValueError,match='source path'):module.derive(link,tmp_path/'view.rrd')


def test_replay_job_passes_all_finalized_chunks_and_retains_native_identity(tmp_path,monkeypatch):
    identifier,storage=bag(tmp_path);runtime=tmp_path/'runtime';runtime.mkdir();profiles={}
    def profile(key,value=None):
        if value is not None:profiles[key]=value
        return profiles.get(key)
    lab=SimpleNamespace(config={'runtime':str(runtime),'native_data_root':str(tmp_path),'min_available_gb':8},
        journal=SimpleNamespace(profile=profile),native=SimpleNamespace(request=AsyncMock(return_value={'records':[{'id':identifier,'phase':'complete'}]})))
    monkeypatch.setattr('homebrain.lab.workload.inspect',AsyncMock(return_value={'profile':'Idle','inference_permitted':True}))
    monkeypatch.setattr('homebrain.lab.replay.psutil.virtual_memory',lambda:SimpleNamespace(available=16*2**30))
    replay=Replay(lab);replay.run=AsyncMock();original={p.name:p.read_bytes() for p in storage.iterdir()}
    async def execute():
        result=await replay.derive(identifier);await asyncio.gather(*replay.tasks);return result
    result=asyncio.run(execute());assert result['id']==identifier and result['state']=='pending'
    replay.run.assert_awaited_once_with(identifier,native_sources(tmp_path,identifier))
    assert original=={p.name:p.read_bytes() for p in storage.iterdir()}
