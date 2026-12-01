"""Authenticated operator reference images; never policy input or qualification."""
import hashlib
import json
from pathlib import Path
import re
from fastapi import HTTPException
from fastapi.responses import FileResponse


def reference(lab, digest, role):
    if not re.fullmatch(r'[a-f0-9]{64}', digest) or role not in ('top', 'wrist'):
        raise ValueError('Unknown motor-card reference')
    root = Path(lab.swarm.registration()['data_root']).resolve() / 'native-motor-intake/card-views'
    manifest = root / (digest + '.json')
    content = manifest.read_bytes()
    if len(content) > 100_000 or hashlib.sha256(content).hexdigest() != digest:
        raise ValueError('Motor-card reference receipt changed')
    rows = [row for row in json.loads(content)['views'] if row['role'] == role]
    if len(rows) != 1:
        raise ValueError('Motor-card camera role is ambiguous')
    row = rows[0]
    path = (root / row['file']).resolve()
    if not path.is_relative_to(root.resolve()) or path.suffix != '.jpg' or path.stat().st_size > 2_000_000:
        raise ValueError('Motor-card image is outside its bounded reference store')
    if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
        raise ValueError('Motor-card image changed after capture')
    return path


def install(api, lab):
    @api.get('/api/lab/v1/motor-card-views/{digest}/{role}')
    def image(digest: str, role: str):
        try:
            path = reference(lab, digest, role)
            return FileResponse(path, media_type='image/jpeg', headers={'Cache-Control': 'no-store', 'X-Policy-Input': 'false'})
        except (OSError, ValueError, KeyError) as error:
            raise HTTPException(404, str(error)) from error
