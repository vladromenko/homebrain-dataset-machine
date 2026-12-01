import { useEffect, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { StudioPlayback } from './StudioPlayback';
export function RecordingStatus({ session }: any) {
  const native=session.recording || {};
  const saved=savedStudioRecording(session);
  const progress=useNativeSamples(native),progressing=progress.recent;
  const elapsed=native.episode_elapsed_s;
  const timer=typeof elapsed==='number' ? `${Math.floor(elapsed/60).toString().padStart(2,'0')}:${Math.floor(elapsed%60).toString().padStart(2,'0')}` : '—';
  const writing=native.state==='recording'||native.phase==='recording';
  const duration=native.settings?.episode_seconds;
  const state=writing&&!progressing?(progress.confirmed?'No recent native sample progress':'Waiting for native samples'):native.state||native.phase||'No native recording bound';
  return <><div className="recording-status"><Badge variant={writing&&progressing ? 'default':'outline'}>{saved?'Native episode retained':state}</Badge>
    {saved?<span>{saved.identifier}</span>:<><strong>{timer}</strong><span>{native.frames_written ?? native.frames ?? 0} native frames</span></>}
    {typeof duration==='number'&&Number.isFinite(duration)&&duration>0&&<span>Automatic finish: {duration} s</span>}
    <span>{saved?'Robot':'Input target'}: {session.robot_id.toUpperCase()}</span></div>
    {saved&&<div><StudioPlayback key={`${saved.dataset}/${saved.identifier}`} {...saved}/></div>}</>;
}

function useNativeSamples(native:any) {
  const identifier=`${native.session_id||''}/${native.episode_id||''}`;
  const count=Number(native.frames_written??native.frames??0);
  const active=native.active===true;
  const [sample,setSample]=useState({identifier:'',count:0,lastProgressAt:null as number|null,confirmed:false});
  const [now,setNow]=useState(()=>performance.now());
  useEffect(()=>{const at=performance.now();setSample(previous=>nativeSampleProgress(previous,identifier,count,active,at));setNow(at);},[identifier,count,active]);
  useEffect(()=>{const timer=setInterval(()=>setNow(performance.now()),500);return()=>clearInterval(timer);},[]);
  return {recent:nativeSamplesRecent(sample,identifier,active,now),confirmed:sample.identifier===identifier&&sample.confirmed};
}

export function nativeSampleProgress(previous:any,identifier:string,count:number,active:boolean,now:number) {
  const retained=active&&previous.identifier===identifier&&Number.isFinite(count)&&count>=previous.count;
  const increased=retained&&count>previous.count;
  return {identifier,count,lastProgressAt:increased?now:retained?previous.lastProgressAt:null,
    confirmed:!!(increased||(retained&&previous.confirmed))};
}

export function nativeSamplesRecent(sample:any,identifier:string,active:boolean,now:number) {
  const age=sample.lastProgressAt===null?Infinity:now-sample.lastProgressAt;
  return active&&sample.identifier===identifier&&age>=0&&age<=4000;
}

function savedStudioRecording(session:any) {
  const dataset=session.native_ids?.studio_dataset_id||session.native_ids?.dataset_id;
  const identifier=session.native_ids?.native_episode_id||session.native_ids?.episode_id;
  const retained=['saved','observe','review','retained','needs_review','reviewed','complete','incomplete'].includes(session.state);
  if(session.robot_id!=='so101'||!retained||session.recording?.active||!dataset||!identifier)return null;
  return {dataset,identifier};
}
