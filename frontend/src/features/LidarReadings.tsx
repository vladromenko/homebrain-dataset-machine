import { useEffect, useState } from 'react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { api, lab } from '@/lib/api';

type Scan = {stream:string;frame_id?:string;source?:string;sequence?:number;age_s:number|null;
  fresh:boolean;status:string;nearest_m:number|null;ranges_m:(number|null)[];
  angle_min:number;angle_increment:number;beam_stride:number;sample_count:number;valid_count:number};
type Reading = {robot_id:string;scans:Scan[];freshness_limit_s:number;received:number;roundTrip:number};

function useLidar(robot:string) {
  const [reading,setReading]=useState<Reading|null>(null);
  const [error,setError]=useState('');
  const [now,setNow]=useState(performance.now());
  useEffect(()=>{
    setReading(null);setError('');let done=false;let timer:ReturnType<typeof setTimeout>;
    const abort=new AbortController();
    async function refresh() {
      const started=performance.now();
      try {
        if(!document.hidden) {
          const data=await api(`${lab}/lidar/${robot}`,undefined,abort.signal);
          if(!done){setReading({...data,received:performance.now(),roundTrip:(performance.now()-started)/1000});setError('');}
        }
      } catch(failure) {if(!done)setError(String(failure));}
      if(!done)timer=setTimeout(refresh,500);
    }
    refresh();const clock=setInterval(()=>setNow(performance.now()),200);
    return ()=>{done=true;abort.abort();clearTimeout(timer);clearInterval(clock);};
  },[robot]);
  return {reading:reading?.robot_id===robot?reading:null,error,now};
}

export function LidarReadings({robot,compact=false}:{robot:string;compact?:boolean}) {
  if(robot==='so101')return null;
  return <MobileLidar key={robot} robot={robot} compact={compact}/>;
}

function MobileLidar({robot,compact}:{robot:string;compact:boolean}) {
  const {reading,error,now}=useLidar(robot);
  return <section className={`lidar-panel${compact?' lidar-compact':''}`} aria-label={`${robot.toUpperCase()} lidar`}>
    <h3>Lidar distances</h3>{!compact&&<p className="muted">Metres · read-only native observations · live values expire after 1 s</p>}
    {error && <p role="status">Lidar connection unavailable. Retrying automatically.</p>}
    {!reading && !error && <p role="status">Waiting for native lidar measurements…</p>}
    <div className="lidar-grid">{reading?.scans.map(scan=>{
      const age=scan.age_s==null?null:scan.age_s+reading.roundTrip+Math.max(0,now-reading.received)/1000;
      const fresh=scan.fresh&&age!=null&&age<=reading.freshness_limit_s;
      return <LidarScan key={scan.stream} scan={scan} age={age} fresh={fresh} compact={compact}/>;
    })}</div>
    {!compact&&<p className="muted">Each plot uses its sensor's own angles. Robot direction and world position are not inferred; missing returns do not mean free space.</p>}
  </section>;
}

function LidarScan({scan,age,fresh,compact}:{scan:Scan;age:number|null;fresh:boolean;compact:boolean}) {
  return <Card className="lidar-scan" aria-label={`Lidar ${scan.stream}`}>
    <div className="lidar-title"><strong>{scan.stream}</strong><Badge variant={fresh?'default':'outline'}>{fresh?'Live':scan.status==='unavailable'?'Unavailable':'Stale'}</Badge></div>
    <p className="lidar-nearest">Nearest return <strong>{fresh&&scan.nearest_m!=null?`${scan.nearest_m.toFixed(2)} m`:'—'}</strong></p>
    <p>{age==null?'Source age unknown':`Source age ${age.toFixed(2)} s`}{fresh?` · ${scan.valid_count}/${scan.sample_count} valid beams`:''}</p>
    {fresh ? compact?<details><summary>Scan plot · sensor angles</summary><LidarPlot scan={scan}/></details>:<LidarPlot scan={scan}/> : <div className="lidar-missing">Waiting for fresh source data.</div>}
    <small>{scan.frame_id||'Frame unknown'} · {scan.source||'Native source unavailable'}</small>
  </Card>;
}

function LidarPlot({scan}:{scan:Scan}) {
  const maximum=5;
  const points=scan.ranges_m.flatMap((range,index)=>{
    if(range==null||!Number.isFinite(range)||range<0||range>maximum)return [];
    const angle=scan.angle_min+index*scan.beam_stride*scan.angle_increment;
    return [{x:110+Math.cos(angle)*range/maximum*95,y:110-Math.sin(angle)*range/maximum*95}];
  });
  return <svg className="lidar-plot" viewBox="0 0 220 220" role="img" aria-label={`${scan.stream} sensor-local returns within 5 metres`}>
    {[1,3,5].map(radius=><g key={radius}><circle cx="110" cy="110" r={radius/maximum*95} fill="none" stroke="currentColor" opacity=".2"/>
      <text x="112" y={110-radius/maximum*95+12} fontSize="10" fill="currentColor">{radius} m</text></g>)}
    <path d="M15 110H205M110 15V205" stroke="currentColor" opacity=".15"/>
    {points.map((point,index)=><circle key={index} cx={point.x} cy={point.y} r="1.5" fill="currentColor"/>)}
    <circle cx="110" cy="110" r="3" fill="currentColor"/><text x="181" y="123" fontSize="10" fill="currentColor">0°</text>
  </svg>;
}
