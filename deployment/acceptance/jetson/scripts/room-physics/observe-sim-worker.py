"""Bounded GET-only native observation load for actual deployed browser checks."""
import argparse,hashlib,json,signal,threading,time,urllib.request
from pathlib import Path
import numpy as np
from explorer4.sim.sensor_codec import decode

parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,choices=(8032,8038),default=8038);parser.add_argument('--seconds',type=int,default=300);args=parser.parse_args()
OUT=Path('outputs/verification')/('sim-observation-client-'+time.strftime('%Y-%m-%dT%H-%M-%SZ',time.gmtime()));OUT.mkdir();done=threading.Event()
for kind in (signal.SIGTERM,signal.SIGINT):signal.signal(kind,lambda *_:done.set())
report={'scope':'Bounded GET-only observations from the explicitly opened native simulation. No control, lease, writer or physical endpoint requests. Qualify together with actual UI/native episode evidence.','port':args.port,'requests':{'state':0,'packet':0},'states':[],'packets':[],'errors':[],'pending':0,'contexts':{}};seen=False;missing=None;next_packet=0;next_save=0;end=time.monotonic()+args.seconds


def request(path):
    start=time.monotonic()
    with urllib.request.urlopen('http://127.0.0.1:'+str(args.port)+path,timeout=4) as response:
        return response.status,response.read(),time.monotonic()-start


def snapshot(packet,elapsed):
    meta=packet['meta'];arrays=packet['arrays'];key=meta['world_id']+':'+meta['timeline_id'];context=report['contexts'].setdefault(key,{'world_id':meta['world_id'],'timeline_id':meta['timeline_id'],'rgb_hashes':{},'packets':0})
    if not context['packets']:(OUT/(meta['world_id']+'-'+meta['timeline_id']+'-metadata.json')).write_text(json.dumps(meta,indent=2)+'\n')
    row={'world_id':meta['world_id'],'timeline_id':meta['timeline_id'],'simulation_time_ns':meta['simulation_time_ns'],'host_received_ns':time.monotonic_ns(),'request_seconds':elapsed,'source_age_s':(time.monotonic_ns()-meta['sampled_host_monotonic_ns'])/1e9,'arrays':{}}
    for name,value in arrays.items():
        item={'shape':list(value.shape),'dtype':str(value.dtype)}
        if name.endswith('__rgb'):
            digest=hashlib.sha256(value.tobytes()).hexdigest();item['sha256']=digest
            hashes=context['rgb_hashes'].setdefault(name,[])
            if digest not in hashes:hashes.append(digest)
        else:item['finite_fraction']=float(np.isfinite(value).mean())
        row['arrays'][name]=item
    context['packets']+=1;report['packets'].append(row)


def save():
    target=OUT/'report.json';temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(report,indent=2)+'\n');temporary.replace(target)


try:
    while not done.is_set() and time.monotonic()<end:
        started=time.monotonic()
        try:
            code,raw,elapsed=request('/observations/state');value=json.loads(raw);assert code==200 and value['domain']=='SIM' and value['schema']=='explorer.sim-observation-state.v1'
            seen=True;missing=None;report['requests']['state']+=1;report['states'].append({'world_id':value['world_id'],'timeline_id':value['timeline_id'],'simulation_time_ns':value['simulation_time_ns'],'host_received_ns':time.monotonic_ns(),'request_seconds':elapsed,'robots':{name:{'base':v['base'],'joints':v['joints']} for name,v in value['robots'].items()}})
            if time.monotonic()>=next_packet:
                code,raw,elapsed=request('/observations/packet');next_packet=time.monotonic()+.5;report['requests']['packet']+=1
                if code==202:
                    pending=json.loads(raw);report['pending']+=1
                    if pending.get('error'):report['errors'].append({'kind':'native_cache','error':pending['error']})
                else:assert code==200;snapshot(decode(raw),elapsed)
        except OSError as error:
            if seen:
                missing=missing or time.monotonic()
                if time.monotonic()-missing>1.5:report['source_closed']=True;done.set()
        except Exception as error:report['errors'].append({'kind':'invalid_observation','error':repr(error)});done.set()
        if time.monotonic()>=next_save:save();next_save=time.monotonic()+1
        done.wait(max(0,.1-(time.monotonic()-started)))
    report['observation_count']=len(report['packets']);report['maximum_source_age_s']=max((p['source_age_s'] for p in report['packets']),default=None);report['status']='OBSERVED_READONLY_NATIVE_SIMULATION_STREAMS' if report['packets'] and not report['errors'] else 'INCOMPLETE_OBSERVATION_CHECK'
finally:save();print(json.dumps({'status':report.get('status'),'errors':report['errors'],'packets':len(report['packets']),'report':str(OUT/'report.json')}))
