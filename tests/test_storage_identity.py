"""An absent external mount must never become a recording directory on root."""
import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from homebrain.lab.storage import inspect,require


def test_wrong_volume_and_absent_destination_do_not_create_directories(tmp_path,monkeypatch):
    expected={'path':str(tmp_path/'absent'),'uuid':'external'}
    with pytest.raises(ValueError,match='absent'): inspect(expected)
    assert not (tmp_path/'absent').exists()
    expected['path']=str(tmp_path)
    read=Mock(return_value=json.dumps({'filesystems':[{'target':'/','uuid':'system','fstype':'ext4'}]}))
    monkeypatch.setattr('homebrain.lab.storage.subprocess.check_output',read)
    with pytest.raises(ValueError,match='Wrong destination volume'): inspect(expected)


def test_verified_destination_free_space_and_required_configuration(tmp_path,monkeypatch):
    monkeypatch.setattr('homebrain.lab.storage.subprocess.check_output',lambda *a,**k:
        json.dumps({'filesystems':[{'target':'/mnt/known','uuid':'external','fstype':'ext4'}]}))
    monkeypatch.setattr('homebrain.lab.storage.shutil.disk_usage',lambda _:SimpleNamespace(free=2000))
    target={'path':str(tmp_path),'uuid':'external','min_free_bytes':1000}
    lab=SimpleNamespace(config={'require_storage_identity':True,'storage_targets':{'recording:so101':target}})
    assert require(lab,'recording','so101')['uuid']=='external'
    target['min_free_bytes']=3000
    with pytest.raises(ValueError,match='Insufficient'):require(lab,'recording','so101')
    with pytest.raises(ValueError,match='not configured'):require(lab,'training')
