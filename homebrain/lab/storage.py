"""Verify existing destination volumes before any recording or training effect."""
import json
import shutil
import subprocess
from pathlib import Path


def inspect(target):
    path = Path(target['path'])
    if not path.is_dir():
        raise ValueError('Configured storage is absent: '+str(path)+'. Restore its existing volume; no replacement directory was created.')
    result = subprocess.check_output(['findmnt','--json','--target',str(path),'-o','TARGET,UUID,FSTYPE'],text=True)
    mount, = json.loads(result)['filesystems']
    if mount.get('uuid') != target['uuid']:
        raise ValueError('Wrong destination volume for '+str(path)+'. Expected UUID '+target['uuid']+'.')
    free = shutil.disk_usage(path).free
    if free < target.get('min_free_bytes',1073741824):
        raise ValueError('Insufficient free space on the verified destination '+str(path)+'. Historical data is retained.')
    return {'path':str(path),'uuid':mount['uuid'],'mountpoint':mount['target'],
            'filesystem':mount['fstype'],'free_bytes':free,'source':'current OS volume identity'}


def require(lab, purpose, robot=None):
    keys = (purpose+':'+robot,purpose) if robot else (purpose,)
    targets = lab.config.get('storage_targets',{})
    selected = next((targets[key] for key in keys if key in targets),None)
    if selected is None:
        if lab.config.get('require_storage_identity'):
            raise ValueError('Destination volume identity is not configured for '+keys[0]+'.')
        return {'status':'fixture_or_legacy_unconfigured','verified':False}
    return inspect(selected)
