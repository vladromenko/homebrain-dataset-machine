"""Saved operator references retain exact identities and cannot expose arbitrary files."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from homebrain.lab.setup_views import listing, install


def fixture(tmp_path):
    folder=tmp_path/'so101-pilot/framing-previews/capture'
    folder.mkdir(parents=True)
    (folder/'top.jpg').write_bytes(b'\xff\xd8native-framing-fixture\xff\xd9')
    digest=hashlib.sha256((folder/'top.jpg').read_bytes()).hexdigest()
    record={'homebrain_boot_id':'previous-boot','studio':{'receipt':str(folder/'receipt.json'),
        'captured_at':'2026-11-29T00:00:00Z','frames':[{'role':'top','file':'top.jpg','native_jpeg_sha256':digest}]}}
    (tmp_path/'lab').mkdir()
    path=tmp_path/'lab/station-views.json';path.write_text(json.dumps(record))
    lab=SimpleNamespace(swarm=SimpleNamespace(registration=lambda:{'data_root':str(tmp_path)}),
        journal=SimpleNamespace(profile=lambda _: {'requires_recheck':True}))
    return lab,record,path,folder


def test_saved_setup_is_distinct_from_live_and_old_digest_is_not_replaced(tmp_path):
    lab,record,path,folder=fixture(tmp_path)
    result=listing(lab)
    assert result['current_boot'] is False and result['geometry_requires_recheck'] is True
    assert result['views'][0]['policy_input'] is False and 'tank/front' in result['missing_views']
    app=FastAPI();install(app,lab)
    with TestClient(app) as client:
        url=result['views'][0]['url']
        assert client.get(url).content==(folder/'top.jpg').read_bytes()
        record['studio']['captured_at']='later';path.write_text(json.dumps(record))
        assert client.get(url).status_code==404


def test_setup_reference_rejects_changed_bytes_and_escaped_export(tmp_path):
    lab,record,path,folder=fixture(tmp_path)
    (folder/'top.jpg').write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'):listing(lab)
    record['studio']['receipt']=str(tmp_path/'foreign/receipt.json')
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError,match='outside'):listing(lab)


def test_existing_native_framing_directory_link_keeps_exact_export_boundary(tmp_path):
    lab,record,path,folder=fixture(tmp_path)
    original=folder.parent
    retained=tmp_path/'existing-native-framing'
    original.rename(retained)
    original.symlink_to(retained,target_is_directory=True)
    assert listing(lab)['views'][0]['role']=='top'
    outside=tmp_path/'unrelated.jpg';outside.write_bytes((folder/'top.jpg').read_bytes())
    (folder/'top.jpg').unlink();(folder/'top.jpg').symlink_to(outside)
    with pytest.raises(ValueError,match='outside'):listing(lab)
