"""Explicitly synthetic preflight status; never admissible physical evidence."""
import time


def snapshot(native):
    from smart_swarm.attended_so101 import DEVICES,FLAGS
    return {**dict.fromkeys(FLAGS,False),'inventory_present':dict.fromkeys(DEVICES,True),
        'native_device_identities':{key:'fixture/'+key for key in DEVICES},
        'native_camera_preview':{key:{'fresh':True} for key in ('wrist','top')},
        'native_stop_generation':native.generation,'native_stop_state':{'teleoperation':'devices_closed'},
        'native_following_readback':{'source':'synthetic_test','calibration_sha256':{}},
        'native_calibration_readback':{},'native_calibration_readback_monotonic_ns':{},'technical_only':True}


def window(before,after,started,finished):
    if any(row['native_following_readback']['source']!='synthetic_test' for row in (before,after)) or after['native_stop_generation']<=before['native_stop_generation']:
        raise ValueError('Replay must receive explicit fixture STOP before synthetic confirmation')


def framing(native):
    return {'scope':'existing native technical recording replay','technical_only':True,'physical_preflight_verified':False,
            'native_stop_generation':native.generation,'observed_ns':time.monotonic_ns()}


def technical_only(*args,**kwargs):
    raise ValueError('Technical replay retained. Synthetic source cannot be admitted as a physical demonstration.')
