import { Badge } from '@/components/ui/badge';
import { StudioPlayback } from './StudioPlayback';
export function RecordingStatus({ session }: any) {
  const native=session.recording || {};
  const saved=savedStudioRecording(session);
  const elapsed=native.episode_elapsed_s;
  const timer=typeof elapsed==='number' ? `${Math.floor(elapsed/60).toString().padStart(2,'0')}:${Math.floor(elapsed%60).toString().padStart(2,'0')}` : '—';
  return <><div className="recording-status"><Badge variant={native.state==='recording' || native.phase==='recording' ? 'default':'outline'}>{saved?'Native episode retained':native.state || native.phase || 'No native recording bound'}</Badge>
    {saved?<span>{saved.identifier}</span>:<><strong>{timer}</strong><span>{native.frames_written ?? native.frames ?? 0} native frames</span></>}
    <span>{saved?'Robot':'Input target'}: {session.robot_id.toUpperCase()}</span></div>
    {saved&&<div><StudioPlayback key={`${saved.dataset}/${saved.identifier}`} {...saved}/></div>}</>;
}

function savedStudioRecording(session:any) {
  const dataset=session.native_ids?.studio_dataset_id||session.native_ids?.dataset_id;
  const identifier=session.native_ids?.native_episode_id||session.native_ids?.episode_id;
  const retained=['saved','review','needs_review','reviewed','complete','incomplete'].includes(session.state);
  if(session.robot_id!=='so101'||!retained||session.recording?.active||!dataset||!identifier)return null;
  return {dataset,identifier};
}
