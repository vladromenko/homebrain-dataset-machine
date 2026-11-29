"""Compare saved native recording timing; never grants inference or physical qualification."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path

MEMORY_FLOOR = 8 * 1024**3
STATUS_URLS = {'studio':'http://127.0.0.1:8020/api/lab/status',
               'tank':'http://127.0.0.1:8030/api/lab/status',
               'rosmaster':'http://127.0.0.1:8030/api/lab/rosmaster/status'}


def read_json(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def rows(path):
    if path is None:
        return []
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def number(value):
    return type(value) in (int,float) and math.isfinite(value)


def summary(values):
    valid = sorted(value for value in values if number(value) and value >= 0)
    if not valid:
        return {'status':'unknown','samples':0,'min':None,'max':None,'p50':None,'p95':None}
    def percentile(fraction):
        index = (len(valid)-1)*fraction
        low = math.floor(index)
        return valid[low]+(valid[math.ceil(index)]-valid[low])*(index-low)
    return {'status':'observed','samples':len(valid),'min':valid[0],'max':valid[-1],
            'p50':percentile(.5),'p95':percentile(.95)}


def timestamp(row, *names):
    return next((row[name] for name in names if type(row.get(name)) is int and row[name]>0),None)


def frame_timing(records, fps, gap_factor):
    stamps = [timestamp(row,'observation_timestamp_ns','timestamp_ns') for row in records]
    periods = [(right-left)/1e6 for left,right in zip(stamps,stamps[1:]) if left is not None and right is not None]
    delays = []
    for row in records:
        measured = timestamp(row,'state_timestamp_ns')
        applied = timestamp(row,'action_timestamp_ns','action_send_end_ns')
        if measured is not None and applied is not None:
            delays.append((applied-measured)/1e6)
    nominal = 1000/fps if number(fps) and fps>0 else None
    threshold = nominal*gap_factor if nominal is not None else None
    return {'frames':len(records),'frame_period_ms':summary(periods),
            'missing_observation_timestamps':sum(value is None for value in stamps),
            'nonmonotonic_intervals':sum(value<=0 for value in periods),
            'capture_gap_threshold_ms':threshold,'capture_gap_definition':'declared gap factor times native requested period',
            'capture_gap_count':sum(value>threshold for value in periods) if threshold is not None else None,
            'action_state_delay_ms':summary(delays),'negative_action_state_delays':sum(value<0 for value in delays),
            'missing_action_state_pairs':len(records)-len(delays),
            'action_timing_note':'Only original state and transmitted-action timestamps; action_available/effective times are not substituted.'}


def camera_timing(records):
    ages,skews,reused,dropped = {},[],{},{}
    unknown_clock_rows = 0
    for row in records:
        cameras = row.get('cameras') or {}
        clocks = {value.get('source_clock') for value in cameras.values()}
        standard = row.get('schema_version')=='so101-raw-v1'
        explicit = {clock for clock in clocks if clock}
        compatible = len(explicit)<=1 and (standard or bool(explicit))
        observed_clock = row.get('observation_clock',row.get('clock_domain'))
        age_compatible = standard and not explicit or bool(observed_clock) and explicit=={observed_clock}
        observed = timestamp(row,'observation_timestamp_ns','timestamp_ns')
        times = [timestamp(value,'timestamp_ns') for value in cameras.values()]
        if cameras and not compatible:
            unknown_clock_rows += 1
        if compatible and len(times)>1 and all(value is not None for value in times):
            skews.append((max(times)-min(times))/1e6)
        for name,value in cameras.items():
            captured = timestamp(value,'timestamp_ns')
            if age_compatible and observed is not None and captured is not None:
                ages.setdefault(name,[]).append((observed-captured)/1e6)
            if isinstance(value.get('reused'),bool):
                reused[name] = reused.get(name,0)+int(value['reused'])
            count = value.get('dropped_since_previous')
            if type(count) is int and count>=0:
                dropped[name] = dropped.get(name,0)+count
    return {'camera_age_ms':{name:summary(values) for name,values in ages.items()},
            'camera_skew_ms':summary(skews),'negative_camera_ages':sum(value<0 for values in ages.values() for value in values),'native_reused_frames':reused or None,
            'native_dropped_frames':dropped or None,'unknown_camera_clock_rows':unknown_clock_rows,
            'missing_camera_timing':'Unknown where the saved sidecar has no compatible camera timestamps; no cross-clock subtraction.'}


def recording_view(native):
    record = native.get('recording')
    record = record if isinstance(record,dict) else native
    phase = record.get('state',record.get('phase'))
    identifier = record.get('session_id') or record.get('episode') or native.get('session_id')
    active = record.get('active',record.get('thread_active',native.get('thread_active')))
    writing = phase=='recording' and active is True
    if isinstance(native.get('recording'),bool):
        writing = writing and native['recording']
    return record,identifier,writing


def status_timing(samples):
    memory,backlog,generations,errors,stop_states,watchdogs,confirmations = [],[],[],[],[],[],[]
    for sample in samples:
        native = sample.get('native',{})
        record,_,_ = recording_view(native)
        memory.append(sample.get('memory_available_bytes'))
        backlog.append(record.get('writer_queue'))
        generation = native.get('hardware_stop_generation',native.get('generation'))
        if type(generation) is int:
            generations.append(generation)
        for owner in (record,(native.get('teleoperation') or {})):
            if owner.get('stop_errors') is not None:
                errors.append(owner['stop_errors'])
            if owner.get('hardware_stop_state') is not None:
                stop_states.append(owner['hardware_stop_state'])
        if isinstance(native.get('physical_stop_confirmed'),bool):
            confirmations.append(native['physical_stop_confirmed'])
        if native.get('watchdog') is not None:
            watchdogs.append(native['watchdog'])
    valid = [value for value in memory if number(value) and value>=0]
    return {'status_samples':len(samples),'memory_available_bytes':summary(valid),'memory_floor_bytes':MEMORY_FLOOR,
            'memory_floor_maintained':all(value>=MEMORY_FLOOR for value in valid) if valid and len(valid)==len(samples) else None,
            'missing_memory_samples':len(samples)-len(valid),'writer_backlog':summary(backlog),
            'stop_generations':generations or None,'stop_generation_changes':sum(a!=b for a,b in zip(generations,generations[1:])) if generations else None,
            'native_stop_states':stop_states or None,'native_stop_errors':errors or None,
            'watchdog_readbacks':watchdogs or None,'physical_stop_confirmed_readbacks':confirmations or None,'physical_stop_achievement':'unknown; separate attended observation required'}


def episode_paths(directory):
    root = Path(directory).resolve()
    candidates = [('episode.json','frames.jsonl'),('provenance.json','research.jsonl')]
    found = [(root/meta,root/frames) for meta,frames in candidates if (root/meta).is_file() and (root/frames).is_file()]
    if len(found)!=1:
        raise ValueError('Choose one native Studio episode or Explorer directory with original timing sidecar')
    return found[0]


def source_identity(metadata, records, samples, meta_path, frame_path):
    provenance = metadata.get('provenance',metadata.get('hardware',{}))
    calibration = metadata.get('calibration',provenance.get('calibration_snapshot',{}))
    boots = {sample['host_boot_id'] for sample in samples if isinstance(sample.get('host_boot_id'),str) and sample['host_boot_id']}
    saved_boot = metadata.get('boot_id') or provenance.get('boot_id')
    if saved_boot:
        boots.add(saved_boot)
    modes = {value for value in (metadata.get('input_mode'),provenance.get('input_mode')) if value}
    fixture = metadata.get('test_only') or metadata.get('synthetic') or metadata.get('source')=='synthetic_test' or metadata.get('domain') in ('sim','fixture')
    fixture = fixture or metadata.get('source') not in (None,'hardware','real')
    fixture = fixture or any(row.get('scope') in ('fixture','synthetic_test') for row in samples)
    scope = 'fixture_or_simulation' if fixture else 'native_file; physical attendance unverified'
    dataset = meta_path.parent.parent.parent/'dataset.json'
    catalogue = read_json(dataset) if meta_path.parent.parent.name in ('episodes','quarantine') and dataset.is_file() else {}
    return {'metadata_path':str(meta_path),'metadata_sha256':digest(meta_path),'frames_path':str(frame_path),
            'frames_sha256':digest(frame_path),'declared_frames_sha256':metadata.get('frames_sha256'),
            'scope':scope,'native_source_revision':metadata.get('code_version',provenance.get('source_commit')),
            'native_source_snapshot_sha256':metadata.get('source_snapshot',{}).get('sha256'),
            'source':metadata.get('source',metadata.get('domain')),'robot_id':metadata.get('robot_id') or (records[0].get('robot_id') if records else None),
            'boot_ids':sorted(boots) or None,'input_modes':sorted(modes) or None,
            'calibration_sha256':{role:value.get('sha256') for role,value in calibration.get('files',{}).items()} or None,
            'live_calibration':provenance.get('live_calibration') or None,
            'camera_order':metadata.get('cameras') or (list(records[0]['cameras']) if records and 'cameras' in records[0] else None),
            'settings':metadata.get('settings',metadata.get('profile')),'dataset_id':metadata.get('dataset_id'),
            'dataset_catalogue_sha256':digest(dataset) if catalogue else None,
            'dataset_membership_sha256':metadata.get('dataset_sha256',catalogue.get('dataset_sha256')),
            'dataset_catalogue_scope':'Read at comparison time; not proof of recording-time catalogue state',
            'configuration_sha256':sorted({sample['native_configuration_sha256'] for sample in samples if sample.get('native_configuration_sha256')}) or None}


def inspect_recording(directory, status=None, validation=None, gap_factor=1.5):
    meta_path,frame_path = episode_paths(directory)
    metadata,records,samples = read_json(meta_path),rows(frame_path),rows(status)
    fps = metadata.get('fps_requested',metadata.get('profile',{}).get('fps'))
    return {'identity':source_identity(metadata,records,samples,meta_path,frame_path),
            'raw_frame_hash_matches':digest(frame_path)==metadata['frames_sha256'] if metadata.get('frames_sha256') else None,
            'timing':frame_timing(records,fps,gap_factor),'cameras':camera_timing(records),'status':status_timing(samples),
            'native_validation':{'path':str(Path(validation).resolve()),'sha256':digest(validation),'receipt':read_json(validation)} if validation else None,
            'native_recording_status':metadata.get('status',metadata.get('outcome'))}


def compare(baseline, candidate, load_evidence=None):
    keys = ('boot_ids','input_modes','calibration_sha256','camera_order','settings','configuration_sha256','robot_id')
    compatible,unknown,mismatches,conflicts = [],[],[],[]
    for key in keys:
        left,right = baseline['identity'][key],candidate['identity'][key]
        if key in ('boot_ids','input_modes','configuration_sha256') and (left is not None and len(left)!=1 or right is not None and len(right)!=1):
            conflicts.append(key)
        if left is None or right is None or key in conflicts:
            unknown.append(key)
        elif left!=right:
            mismatches.append(key)
        else:
            compatible.append(key)
    deltas = {}
    for name in ('frame_period_ms','action_state_delay_ms'):
        left,right = baseline['timing'][name]['p95'],candidate['timing'][name]['p95']
        deltas[name+'_p95'] = right-left if left is not None and right is not None else None
    return {'schema':'homebrain.recording-load.v1','status':'comparison_for_review; attended qualification not granted',
            'baseline':baseline,'candidate':candidate,'matching_identity_fields':compatible,
            'unknown_identity_fields':unknown,'conflicting_identity_fields':conflicts,'mismatched_identity_fields':mismatches,'candidate_minus_baseline_ms':deltas,
            'qualification_granted':False,'qualification_state_written':False,
            'assistant_load_evidence':{'path':str(Path(load_evidence).resolve()),'sha256':digest(load_evidence),'receipt':read_json(load_evidence)} if load_evidence else None,
            'unmeasured_metrics':['physical STOP observation','disk I/O and thermal behavior unless supplied separately','model response latency unless supplied separately'],
            'limitations':['Timing/cleanup readbacks do not establish physical motion or STOP achievement.',
                'Saved fixture/replay evidence never establishes physical recording concurrency.',
                'Native validation and predeclared profile budgets require separate operator review.']}


def available_memory():
    values = Path('/proc/meminfo').read_text().splitlines()
    return int(next(line.split()[1] for line in values if line.startswith('MemAvailable:')))*1024


def fetch_status(owner):
    import httpx
    with httpx.Client(timeout=1,trust_env=False,follow_redirects=False) as client:
        result = client.get(STATUS_URLS[owner])
        result.raise_for_status()
        if result.status_code!=200:
            raise ValueError('Native passive status must return HTTP200 without redirects')
        return result.json()


def safe_status(native):
    keep = ('state','active','phase','thread_active','session_id','dataset_id','episode_id','episode','frames_written',
            'frames_enqueued','writer_queue','hardware_stop_state','stop_errors','error','input_mode','frames')
    record,_,_ = recording_view(native)
    return {**{key:native[key] for key in ('hardware_stop_generation','generation','physical_stop_confirmed','watchdog') if key in native},
            'recording':{key:record[key] for key in keep if key in record},
            'teleoperation':{key:value for key,value in (native.get('teleoperation') or {}).items() if key in keep}}


def sample_recording(owner, identifier, output, seconds=60, interval=1, configuration=None):
    import re
    if configuration is not None and not re.fullmatch('[a-f0-9]{64}',configuration):
        raise ValueError('Configuration identity must be the exact current workload SHA256')
    if owner not in STATUS_URLS or not identifier or not 0<seconds<=600 or not .2<=interval<=5:
        raise ValueError('Use a known native owner, exact active recording identity and bounded sampling interval')
    if Path(output).exists():
        raise FileExistsError(output)
    first = fetch_status(owner)
    _,actual,writing = recording_view(first)
    if actual!=identifier or not writing:
        raise ValueError('The exact explicitly started native recording is not currently writing')
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    started,running,count = time.monotonic(),True,0
    with Path(output).open('x') as stream:
        native = first
        while running and time.monotonic()-started<seconds:
            _,actual,writing = recording_view(native)
            if actual!=identifier:
                raise ValueError('Native recording identity changed; sampling stopped without any control action')
            entry = {'scope':'passive_native_recording_status; no attended qualification','owner':owner,
                     'host_boot_id':boot,'host_monotonic_ns':time.monotonic_ns(),'recording_id':identifier,
                     'memory_available_bytes':available_memory(),'native_configuration_sha256':configuration,
                     'configuration_hash_source':'provided current workload readback; not recomputed by this sampler',
                     'native':safe_status(native)}
            stream.write(json.dumps(entry,allow_nan=False)+'\n');stream.flush();count+=1
            running = writing and time.monotonic()-started+interval<seconds
            if running:
                time.sleep(interval)
                native = fetch_status(owner)
    return {'samples':count,'path':str(Path(output).resolve()),'qualification_granted':False,
            'stop_achievement':'unknown','native_recording_left_unchanged':True}


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='command',required=True)
    compare_mode = modes.add_parser('compare')
    for side in ('baseline','candidate'):
        compare_mode.add_argument('--'+side,type=Path,required=True)
        compare_mode.add_argument('--'+side+'-status',type=Path)
        compare_mode.add_argument('--'+side+'-validation',type=Path)
    compare_mode.add_argument('--load-evidence',type=Path)
    compare_mode.add_argument('--gap-factor',type=float,default=1.5)
    compare_mode.add_argument('--output',type=Path,required=True)
    sample = modes.add_parser('sample')
    sample.add_argument('--owner',choices=tuple(STATUS_URLS),required=True)
    sample.add_argument('--recording-id',required=True)
    sample.add_argument('--seconds',type=float,default=60)
    sample.add_argument('--interval',type=float,default=1)
    sample.add_argument('--configuration-sha256')
    sample.add_argument('--output',type=Path,required=True)
    return parser.parse_args()


def main():
    args = arguments()
    if args.command=='sample':
        result = sample_recording(args.owner,args.recording_id,args.output,args.seconds,args.interval,args.configuration_sha256)
    else:
        if not math.isfinite(args.gap_factor) or args.gap_factor<=0:
            raise ValueError('Gap factor must be finite and positive')
        baseline = inspect_recording(args.baseline,args.baseline_status,args.baseline_validation,args.gap_factor)
        candidate = inspect_recording(args.candidate,args.candidate_status,args.candidate_validation,args.gap_factor)
        result = compare(baseline,candidate,args.load_evidence)
        with args.output.open('x') as stream:
            stream.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'status':result.get('status','sampled'),'qualification_granted':False}))


if __name__=='__main__':
    main()
