"""Missing or mismatched operator assets cannot masquerade as a ready application."""
import hashlib
import json
from homebrain.build_identity import frontend


def test_missing_build_and_wrong_revision_are_visible(tmp_path):
    assert frontend(tmp_path,'new')['state']=='missing'
    folder=tmp_path/'homebrain/static/lab';folder.mkdir(parents=True)
    (folder/'index.html').write_text('operator')
    manifest={'app_id':'homebrain-lab-operator','source_commit':'old','frontend_hash':'fixture',
              'assets':{'index.html':hashlib.sha256(b'operator').hexdigest()}}
    (folder/'build.json').write_text(json.dumps(manifest))
    assert frontend(tmp_path,'new')['state']=='mismatch'
    assert frontend(tmp_path,'old')['matches_backend']
    (folder/'index.html').write_text('changed after build')
    assert frontend(tmp_path,'old')['assets_verified'] is False
