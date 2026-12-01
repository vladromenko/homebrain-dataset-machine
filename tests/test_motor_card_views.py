"""Private operator references remain immutable and cannot read arbitrary files."""
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import Mock
from homebrain.project_adapters.swarm import Swarm
import pytest
from homebrain.lab.motor_card_views import reference


def fixture(tmp_path, file='top.jpg'):
    root=tmp_path/'native-motor-intake/card-views'
    root.mkdir(parents=True)
    image=root/'top.jpg';image.write_bytes(b'captured-reference-fixture')
    body=json.dumps({'views':[{'role':'top','file':file,'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}]}).encode()
    digest=hashlib.sha256(body).hexdigest();(root/(digest+'.json')).write_bytes(body)
    lab=SimpleNamespace(swarm=Mock(spec=Swarm,registration=Mock(return_value={'data_root':str(tmp_path)})))
    return lab,root,image,digest


def test_unchanged_reference_readback_then_modified_pixels_rejected(tmp_path):
    lab,root,image,digest=fixture(tmp_path)
    assert reference(lab,digest,'top')==image
    image.write_bytes(b'changed-image')
    with pytest.raises(ValueError,match='changed after capture'):
        reference(lab,digest,'top')


def test_reference_role_and_path_remain_scoped(tmp_path):
    lab,root,image,digest=fixture(tmp_path,'../../../outside.jpg')
    (tmp_path.parent/'outside.jpg').write_bytes(image.read_bytes())
    with pytest.raises(ValueError,match='outside'):
        reference(lab,digest,'top')
    with pytest.raises(ValueError,match='Unknown'):
        reference(lab,digest,'front')
