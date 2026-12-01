import { useEffect, useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { StudioPlayback } from './StudioPlayback';
export function RecordingStatus({ session }: any) {
  const native=session.recording || {};
  const saved=savedStudioRecording(session);
  const progressing=useNativeSamples(native);
  const elapsed=native.episode_elapsed_s;
  const timer=typeof elapsed==='number' ? `${Math.floor(elapsed/60).toString().padStart(2,'0')}:${Math.floor(elapsed%60).toString().padStart(2,'0')}` : '—';
  const writing=native.state==='recording'||native.phase==='recording';
  const duration=native.settings?.episode_seconds;
  const state=writing&&!progressing?'Waiting for native samples':native.state||native.phase||'No native recording bound';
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
  const [sample,setSample]=useState({identifier:'',count:0,progressing:false});
  useEffect(()=>setSample(previous=>({identifier,count,progressing:active&&previous.identifier===identifier&&
    (count>previous.count||previous.progressing)})),[identifier,count,active]);
  return sample.identifier===identifier&&sample.progressing;
}

function savedStudioRecording(session:any) {
  const dataset=session.native_ids?.studio_dataset_id||session.native_ids?.dataset_id;
  const identifier=session.native_ids?.native_episode_id||session.native_ids?.episode_id;
  const retained=['saved','observe','review','retained','needs_review','reviewed','complete','incomplete'].includes(session.state);
  if(session.robot_id!=='so101'||!retained||session.recording?.active||!dataset||!identifier)return null;
  return {dataset,identifier};
}
