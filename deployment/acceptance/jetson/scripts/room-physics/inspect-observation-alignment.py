"""Join actual read-only observation clocks to authoritative native recording samples."""
import json
from pathlib import Path
import numpy as np
from explorer4 import catalog

BASE=Path('outputs/verification');client_path=BASE/'sim-observation-client-2026-11-30T07-46-20Z/report.json';ui_path=BASE/'shared-mobile-arm-recording-2026-11-30T07-46-21.845Z/report.json'
client=json.loads(client_path.read_text());ui=json.loads(ui_path.read_text());group=ui['group'];world,timeline=group['simulation_world_id'],group['timeline_id']
assert ui['status'].startswith('PASS_') and not client['errors'] and ui['native_before']==ui['native_after']
rows={row['id']:row for row in catalog.rows('episodes')};root=Path(rows[group['native_episodes']['so101']]['dataset'])
samples=[json.loads(line) for line in (root/'research.jsonl').read_text().splitlines()];by_time={s['observation_timestamp_ns']:s for s in samples};matches=[]
for row in client['states']:
    stamp=row['simulation_time_ns']+1
    if row['world_id']==world and row['timeline_id']==timeline and stamp in by_time:
        source=np.rad2deg(row['robots']['so101']['joints']['position'][:5]);recorded=np.asarray(by_time[stamp]['observation.state'][:5]);error=float(np.max(np.abs(source-recorded)))
        assert error<1e-4,('Native snapshot/episode state mismatch',stamp,error)
        matches.append({'source_simulation_ns':row['simulation_time_ns'],'native_episode_ns':stamp,'maximum_joint_error_deg':error})
assert len(matches)>=3 and len({row['source_simulation_ns'] for row in matches})>=3
packets=[p for p in client['packets'] if p['world_id']==world and p['timeline_id']==timeline and p['simulation_time_ns']+1 in by_time]
assert packets and all(set(p['arrays'])=={'so101__rgb','rosmaster__rgb','rosmaster__depth','rosmaster__scan','rosmaster__scan_rear','tank__rgb','tank__depth','tank__scan'} for p in packets)
native=json.loads((BASE/'sim-observation-load-native-inspection.json').read_text());assert native['group_episode_id']==group['group_episode_id'] and sum(a['decoded_frames'] for a in native['agents'].values())==60
result={'status':'PASS_ACTUAL_SIM_OBSERVATION_LOAD_CONTROL_RECORDING_CLOCK_AND_NATIVE_STATE_ALIGNMENT','common':ui['source'],
    'native':'fd8f1eee2a8323dcf0ca591988b8cec0f78cdf85','group':group['group_episode_id'],'frames_per_camera':20,'all_frames_decoded':60,
    'ui':str(ui_path),'read_only_observer':str(client_path),'native_readback':'outputs/verification/sim-observation-load-native-inspection.json',
    'read_only_state_requests':client['requests']['state'],'read_only_packets':len(client['packets']),
    'maximum_source_age_s':client['maximum_source_age_s'],'matched_native_joint_states':matches,
    'native_frame_timestamp_offset_ns':1,'matched_packets_during_recording':len(packets),
    'actual_camera_replays_after_reload':len(ui['replays']),'physical_generations_unchanged':True,
    'recording_actor':'codex_agent','capture_class':'TECHNICAL','training_eligible':False,
    'scope':'Shared My Room actual SO101 shoulder-pan both directions, pre-record STOP/release/camera navigation/save/replay with optional diagnostic reads. No physical movement, DDS/RViz sensor route or raw scanner-rate qualification.'}
(BASE/'sim-observation-load-current-acceptance.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':result['status'],'matched_states':len(matches),'matched_packets':len(packets),'maximum_error_deg':max(r['maximum_joint_error_deg'] for r in matches)}))
