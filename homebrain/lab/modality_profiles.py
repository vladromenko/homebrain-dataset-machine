"""Qualification belongs to a measured modality and exact native configuration."""
import hashlib
import json
import re
from pathlib import Path

BOOT_ID = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
QUALIFIED = {'Manual control':'qualified_native_manual_control','Recording':'qualified_native_recording'}


def identity(studio,explorer,recorders,config=None):
    cameras={name:{key:camera.get('stream',{}).get(key) for key in ('device','width','height','fps_reported','pixel_format_reported')}
             for name,camera in studio.get('preview',{}).get('cameras',{}).items()}
    control=studio.get('teleoperation',{})
    files=control.get('provenance',{}).get('calibration_snapshot',{}).get('files',{})
    inference_keys=('model','gpu_layers','threads','context','batch_threads','model_load_mode','microphone_preferred')
    value={'boot_id':BOOT_ID,'cameras':cameras,'explorer_source':explorer.get('startup_source_sha256'),
           'recorders':recorders,'studio_settings':control.get('settings'),
           'input_mode':control.get('input_mode','leader'),'calibration':{name:row.get('sha256') for name,row in files.items()},
           'inference':{name:(config or {}).get(name) for name in inference_keys}}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def permissions(lab,profile,configuration,available):
    qualified=lab.journal.profile('modality_qualifications') or {}
    memory=available>=lab.config['min_available_gb']
    result={'typed_facts':True,'scoped_memory':True,'indexing':profile=='Idle' and memory}
    for modality in ('text','vision','asr','tts'):
        record=qualified.get(modality,{})
        measured=record.get('status')==QUALIFIED.get(profile) and record.get('source')=='attended_native'
        measured=measured and record.get('native_configuration_sha256')==configuration
        measured=measured and bool(re.fullmatch('[a-f0-9]{64}',str(record.get('comparison_sha256',''))))
        result[modality]=bool(memory and (profile=='Idle' or profile in QUALIFIED and measured))
    return result


async def require(lab,modality):
    from .workload import inspect
    load=await inspect(lab)
    if not load['modalities'].get(modality,False):
        raise PermissionError('Local '+modality+' is yielding to '+load['profile'].lower()+'. Direct controls and native guidance remain available; this modality needs memory headroom and its own measured workload profile.')
    return load
