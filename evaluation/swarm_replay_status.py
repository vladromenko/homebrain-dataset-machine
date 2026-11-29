"""Explicitly synthetic preflight status; never admissible physical evidence."""
import time


def commands(native):
    packets=getattr(native,'replay_inputs',[])
    arm=[row for row in packets if any(value and name!='gripper' for name,value in row['velocities'].items())]
    grip=[row for row in packets if row['velocities'].get('gripper')]
    neutral=[row for row in packets if not any(row['velocities'].values())]
    return {'applied_arm_samples':len(arm),'applied_gripper_samples':len(grip),
            'last_applied_arm_ns':arm[-1]['time_ns'] if arm else None,
            'last_applied_gripper_ns':grip[-1]['time_ns'] if grip else None,
            'neutral_samples':len(neutral),'last_neutral_ns':neutral[-1]['time_ns'] if neutral else None,
            'source':'synthetic accepted browser packets; physical movement unverified'}


def snapshot(native):
    from smart_swarm.attended_so101 import DEVICES,FLAGS
    mode=native.input_mode or 'leader'
    stamps={arm:getattr(native,'replay_started_ns',0) for arm in ('leader','follower')}
    digests={'leader':'a'*64,'follower':'b'*64}
    proof=commands(native)
    sample=max([stamp for stamp in (proof['last_applied_arm_ns'],proof['last_applied_gripper_ns'],stamps['follower']) if stamp is not None])
    active=bool(native.controlled or native.recording)
    return {**dict.fromkeys(FLAGS,False),'recording_active':bool(native.recording),
        'teleoperation_active':bool(native.controlled and not native.recording),'native_arm_hardware_open':active,
        'inventory_present':dict.fromkeys(DEVICES,True),'native_device_identities':{key:'fixture/'+key for key in DEVICES},
        'native_camera_preview':{key:{'fresh':True} for key in ('wrist','top')},
        'native_stop_generation':native.generation,'native_stop_state':{'teleoperation':None if active else 'devices_closed'},
        'native_saved_calibration':{'valid':True,'sha256':digests,'source':'validated_saved_calibration_files','live_readback':False,
            'checked_monotonic_ns':time.monotonic_ns(),'fixture_only':True},
        'native_following_readback':{'source':'synthetic_test','input_mode':mode,'phase':'manual' if mode=='manual' else 'following',
            'state':'running' if active else 'stopped','samples':len(getattr(native,'replay_inputs',[])),
            'last_sample_ns':sample,'started_ns':stamps['follower'],'error':None,'stop_errors':[],
            'calibration_sha256':digests,'manual_command_evidence':proof},
        'native_calibration_readback':dict.fromkeys(('leader','follower'),True),
        'native_calibration_readback_monotonic_ns':stamps,'technical_only':True,'physical_preflight_verified':False}


def window(before,after,started,finished,input_mode='leader'):
    if any(row['native_following_readback']['source']!='synthetic_test' for row in (before,after)):
        raise ValueError('Only explicitly synthetic source readbacks are accepted by this replay fixture')
    report=after['native_following_readback']
    if (after['native_stop_generation']<=before['native_stop_generation'] or after['native_stop_state']['teleoperation']!='devices_closed'
            or any(after[key] for key in ('recording_active','teleoperation_active','native_arm_hardware_open'))):
        raise ValueError('Replay needs explicit STOP and idle native writer/controller acknowledgement')
    if report['input_mode']!=input_mode or not started<=report['started_ns']<=finished:
        raise ValueError('Replay needs a fresh explicit control start in the selected input mode')
    if input_mode=='manual':manual_window(report['manual_command_evidence'],started,finished)


def manual_window(proof,started,finished):
    for part in ('arm','gripper'):
        stamp=proof['last_applied_'+part+'_ns']
        if not proof['applied_'+part+'_samples'] or stamp is None or not started<=stamp<=finished:
            raise ValueError('Replay requires accepted browser '+part+' packets within this check')
    if not proof['neutral_samples'] or proof['last_neutral_ns']<max(proof['last_applied_arm_ns'],proof['last_applied_gripper_ns']):
        raise ValueError('Replay requires explicit neutral input after held arm and gripper commands')


def readiness(native,config,input_mode=None):
    from smart_swarm.attended_so101 import attended_status
    current=attended_status(config,snapshot(native),input_mode)
    return {'status':'READY_FOR_SO101_PILOT' if current['current'] else 'SOFTWARE_READY_AWAITING_ATTENDED_CHECK',
            'attended_so101_check':current,'technical_only':True,'physical_preflight_verified':False}


def framing(native):
    return {'scope':'existing native technical recording replay','technical_only':True,'physical_preflight_verified':False,
            'native_stop_generation':native.generation,'observed_ns':time.monotonic_ns()}


def technical_only(*args,**kwargs):
    raise ValueError('Technical replay retained. Synthetic source cannot be admitted as a physical demonstration.')
