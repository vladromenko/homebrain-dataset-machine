"""The operator application must be identifiable and must never silently fall back."""
import hashlib
import json
from pathlib import Path


def frontend(root, revision):
    folder = Path(root)/'homebrain/static/lab'
    try:
        manifest = json.loads((folder/'build.json').read_text())
        if manifest.get('app_id')!='homebrain-lab-operator' or not manifest.get('assets'):
            raise ValueError('Invalid operator build manifest')
        valid = all((folder/name).resolve().is_relative_to(folder.resolve()) and (folder/name).is_file()
                    and hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest for name,digest in manifest['assets'].items())
        match = manifest['source_commit']==revision and valid
        return {**{key:manifest.get(key) for key in ('app_id','source_commit','frontend_hash','built_at')},
                'assets_verified':valid,'matches_backend':match,'state':'ready' if match else 'mismatch'}
    except (OSError,ValueError,KeyError):
        return {'app_id':'homebrain-lab-operator','state':'missing','matches_backend':False,
                'instruction':'Build and deploy the operator frontend for this backend revision. Legacy recovery is at /legacy.'}
