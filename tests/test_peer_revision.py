"""Published peer code remains immutable while its owner edits a different checkout."""
import subprocess
from homebrain.project_adapters.peer_revision import pinned


def test_unpublished_peer_edits_are_preserved_but_never_loaded(tmp_path,monkeypatch):
    source=tmp_path/'peer';source.mkdir()
    def git(*args):
        return subprocess.check_output(['git','-C',str(source),*args],text=True).strip()
    git('init','-q');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
    (source/'module.py').write_text('published=True\n')
    git('add','module.py');git('commit','-qm','Nonphysical fixture source')
    revision=git('rev-parse','HEAD')
    (source/'module.py').write_text('unpublished=True\n')
    monkeypatch.setattr('homebrain.project_adapters.peer_revision.directory',lambda:tmp_path/'handover')
    checkout=pinned({'repository_path':str(source),'source_commit':revision})
    assert checkout!=source and (checkout/'module.py').read_text()=='published=True\n'
    assert (source/'module.py').read_text()=='unpublished=True\n'
    assert pinned({'repository_path':str(source),'source_commit':revision})==checkout


def test_clean_source_is_also_isolated_from_later_owner_edits(tmp_path,monkeypatch):
    source=tmp_path/'clean-peer';source.mkdir()
    def git(*args):
        return subprocess.check_output(['git','-C',str(source),*args],text=True).strip()
    git('init','-q');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid')
    (source/'module.py').write_text('published=True\n')
    git('add','module.py');git('commit','-qm','Nonphysical source identity fixture')
    revision=git('rev-parse','HEAD')
    monkeypatch.setattr('homebrain.project_adapters.peer_revision.directory',lambda:tmp_path/'handover')
    checkout=pinned({'repository_path':str(source),'source_commit':revision})
    assert checkout!=source
    (source/'module.py').write_text('unpublished=True\n')
    assert (checkout/'module.py').read_text()=='published=True\n'
    assert pinned({'repository_path':str(source),'source_commit':revision})==checkout
