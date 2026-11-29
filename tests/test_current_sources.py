"""Retired immutable releases and stale indexed snippets cannot crowd out current code."""
from pathlib import Path
from types import SimpleNamespace
import pytest
from homebrain.store import Store
from homebrain.indexing import retire,index_root
from homebrain.memory_context import attach,retrieve
from homebrain.agent_runtime.tools import search,read


def test_retired_source_is_filtered_before_limit_and_dependent_memory_expires(tmp_path,monkeypatch):
    old=tmp_path/'old';new=tmp_path/'new';old.mkdir();new.mkdir()
    current=new/'current.py';current.write_text('recording current owner procedure')
    store=Store(str(tmp_path/'memory.sqlite'))
    for number in range(22):
        path=old/f'recording-{number}.py';path.write_text('recording recording recording obsolete procedure');store.index(path,'old')
    store.index(current,'new')
    note=store.remember('project','Old recording procedure','source-derived')
    attach(store,note,project='smart-swarm',dependencies={'source_path':str(old/'recording-0.py'),'source_commit':'old'})
    runtime=SimpleNamespace(store=store,lab=SimpleNamespace(swarm=SimpleNamespace(registration=lambda:None)))
    monkeypatch.setattr('homebrain.agent_runtime.source_scope.ROOT',new)
    assert [row['path'] for row in search(runtime,'recording',None,{},'code')]==[str(current)]
    assert retire(store,[str(new)])==22
    assert retrieve(store,'smart-swarm',query='recording')==[]
    with pytest.raises(PermissionError):read(runtime,str(old/'recording-0.py'),{})
    current.write_text('Changed after indexing')
    assert search(runtime,'recording',None,{},'code')==[]
    with pytest.raises(PermissionError):read(runtime,str(current),{})


def test_index_yields_between_files_when_native_admission_changes(tmp_path,monkeypatch):
    store=Store(str(tmp_path/'memory.sqlite'))
    paths=[tmp_path/'first.py',tmp_path/'second.py']
    for path in paths:path.write_text('recording owner')
    monkeypatch.setattr('homebrain.indexing.sources',lambda root:paths)
    monkeypatch.setattr('homebrain.indexing.revision',lambda root:'test-only')
    allowed=[True];original=store.index
    def index(path,revision):
        original(path,revision);allowed[0]=False
    store.index=index
    assert index_root(store,tmp_path,lambda:allowed[0])==0
    with store.db() as db:assert [row[0] for row in db.execute('SELECT path FROM documents')]==[str(paths[0])]
