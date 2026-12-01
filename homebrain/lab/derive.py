"""Derived local RRD view; native MCAP remains the source of truth."""
import hashlib
import json
import sys
import re
from pathlib import Path
import rerun as rr


def derive(source, destination):
    sources=source_paths(source)
    files=[]
    for path in sources:
        with path.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
        files.append({'file':path.name,'bytes':path.stat().st_size,'sha256':digest})
    provenance={'source_files':files,'source_manifest_sha256':hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
        'source_format':'native MCAP','view_format':'derived RRD','training_eligible':False,
        'world_transform':'native frames only; no invented calibration'}
    if len(files)==1:provenance['source_sha256']=files[0]['sha256']
    rr.init('homebrain-native-observation-replay', spawn=False)
    rr.save(str(destination))
    rr.log('provenance', rr.TextDocument(json.dumps(provenance)), static=True)
    rr.log_file_from_path(str(sources[0]) if len(sources)==1 else [str(path) for path in sources],recording=rr.get_global_data_recording())
    rr.get_global_data_recording().flush(timeout_sec=60)
    rr.disconnect()
    return {**provenance,'derived_bytes':destination.stat().st_size}


def source_paths(source):
    paths=[Path(source)] if isinstance(source,(str,Path)) else [Path(path) for path in source]
    if not paths or len(set(paths))!=len(paths) or len({path.parent.resolve() for path in paths})!=1:
        raise ValueError('Expected chunks from one native MCAP bag')
    if any(not path.is_file() or path.is_symlink() or path.resolve()!=path.absolute() or path.suffix!='.mcap' for path in paths):
        raise ValueError('Invalid native MCAP source path')
    if len(paths)>1:
        if any(not re.fullmatch(r'bag_(0|[1-9][0-9]*)\.mcap',path.name) for path in paths):
            raise ValueError('Invalid native MCAP chunk name')
        paths.sort(key=lambda path:int(path.stem.removeprefix('bag_')))
    return paths


if __name__ == '__main__':
    result = derive([Path(value) for value in sys.argv[1:-1]], Path(sys.argv[-1]))
    print(json.dumps(result))
