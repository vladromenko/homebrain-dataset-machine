import hashlib,json,sys
from pathlib import Path
import av,numpy as np
from explorer4 import catalog

GROUP=sys.argv[1] if len(sys.argv)>1 else '9202a56b4481427c871b9f9e49baf34d'
DATA=Path('/home/jetsonnx/.local/share/explorer3')
group=json.loads((DATA/'datasets/sim/groups'/(GROUP+'.json')).read_text())
rows={row['id']:row for row in catalog.rows('episodes')}


def inspect(name,ident):
    row=rows[ident];root=Path(row['dataset']);raw=json.loads((root/'provenance.json').read_text())
    samples=[json.loads(line) for line in (root/'research.jsonl').read_text().splitlines()]
    video=next((root/'videos').rglob('*.mp4'));hashes=[];first=None;differences=[]
    with av.open(str(video)) as media:
        for frame in media.decode(video=0):
            image=frame.to_ndarray(format='rgb24');hashes.append(hashlib.sha256(image.tobytes()).hexdigest())
            if first is None:first=image
            differences.append(float(np.mean(np.max(np.abs(image.astype(np.int16)-first.astype(np.int16)),axis=2)>12)))
    assert len(hashes)==len(samples)==row['frames']==group['frames']
    hardware=raw['hardware'];assert hardware['recording_actor']=='codex_agent' and hardware['capture_class']=='TECHNICAL'
    assert hardware['task_outcome']=='unknown' and hardware['training_eligible'] is False and raw['outcome']=='aborted'
    assert hardware['shared_world_episode_id']==GROUP and hardware['timeline_id']==group['timeline_id']
    assert raw['profile']['fps']==20 and raw['domain']=='sim'
    stamps=[sample['observation_timestamp_ns'] for sample in samples]
    assert set(np.diff(stamps))=={50_000_000}
    result={'episode_id':ident,'camera':hardware['fixed_robot_camera'],'frames':len(samples),'decoded_frames':len(hashes),
        'unique_decoded_frames':len(set(hashes)),'max_changed_pixel_fraction_from_first':max(differences),
        'state_range':np.ptp(np.asarray([s['observation.state'] for s in samples]),axis=0).tolist(),
        'requested_range':np.ptp(np.asarray([s['action'] for s in samples]),axis=0).tolist(),
        'applied_range':np.ptp(np.asarray([s['applied_command'] for s in samples]),axis=0).tolist(),
        'first_timestamp_ns':stamps[0],'last_timestamp_ns':stamps[-1],'interval_ns':50_000_000,'fps':20,
        'input_kinds':sorted({s['input_receipt']['agent_input_kind'] for s in samples}),
        'native_validation':json.loads((DATA/'validation'/('episode-'+ident+'.json')).read_text()),
        'files':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}}
    if name=='tank':
        pose=np.asarray([s['simulator_diagnostics']['pose'] for s in samples]);result['privileged_simulated_pose_range']=np.ptp(pose,axis=0).tolist()
        assert all(s['simulator_diagnostics']['included_in_policy_observation'] is False for s in samples)
        assert all(s['measured_response_kind']=='previous_command_estimate_no_wheel_feedback' for s in samples)
    return result,stamps


agents={};timestamps=[]
for name,ident in group['native_episodes'].items():
    agents[name],stamps=inspect(name,ident);timestamps.append(stamps)
assert all(stamps==timestamps[0] for stamps in timestamps)
result={'status':'PASS_ACTUAL_SHARED_NATIVE_VIDEO_STATE_ACTION_CLOCK_READBACK','domain':'sim','group_episode_id':GROUP,
        'world_id':group['simulation_world_id'],'timeline_id':group['timeline_id'],'frames_per_agent':group['frames'],
        'all_three_timestamp_arrays_identical':True,'recording_actor':'codex_agent','capture_class':'TECHNICAL','task_outcome':'unknown',
        'training_eligible':False,'group':group,'agents':agents,'physical_motion_verified':False}
out=Path(sys.argv[2] if len(sys.argv)>2 else '/home/jetsonnx/Documents/Codex/2026-11-29/files-pasted-by-the-user-homebrain/outputs/verification/shared-sim-native-inspection.json')
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'group_episode_id':GROUP,'frames_per_agent':group['frames'],'all_timestamps_equal':True,
                  'agents':{name:{key:value[key] for key in ('decoded_frames','unique_decoded_frames','state_range','applied_range')} for name,value in agents.items()}}))
