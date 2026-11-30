import {useCallback,useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';
import {Button} from '@/components/ui/button';
import {Card} from '@/components/ui/card';
import {EpisodePlayback} from './EpisodePlayback';
import {SharedGroupReplay} from './SharedEpisodes';

export function CaptureRecovery() {
  const [data,setData]=useState<any>(null),[error,setError]=useState(''),[actor,setActor]=useState('unknown');
  const [job,setJob]=useState<any>(null),[busy,setBusy]=useState(false);
  const load=useCallback(()=>api(`${lab}/simulation-recovery`).then(value=>{
    setData(value);if(value.active_jobs?.length)setJob((current:any)=>current||value.active_jobs[0]);
  }).catch(value=>setError(String(value))),[]);
  useEffect(()=>{load();},[load]);
  useEffect(()=>{if(!job||!['queued','running'].includes(job.state))return;let active=true,inFlight=false;
    const timer=setInterval(()=>{if(inFlight)return;inFlight=true;api(`${lab}/simulation-recovery/jobs/${job.job_id}`).then(value=>{
      if(!active)return;setJob(value);
      if(!['queued','running'].includes(value.state)){load();window.dispatchEvent(new Event('homebrain-native-catalog-refresh'));}
    }).catch(value=>{if(active)setError(String(value));}).finally(()=>{inFlight=false;});},1000);
    return()=>{active=false;clearInterval(timer);};
  },[job?.job_id,job?.state,load]);
  async function recover(row:any) {
    setBusy(true);setError('');
    try{setJob(await api(`${lab}/simulation-recovery`,{kind:row.kind,capture_id:row.capture_id,actor}));}
    catch(value){setError(String(value));}finally{setBusy(false);}
  }
  return <section><h2>Retained simulation captures</h2>
    <p>Recover the committed camera frames through the native save queue. Raw tails stay on disk; outcomes remain unknown and excluded from training.</p>
    {error&&<p role="alert">{error}</p>}{data?.reason&&<p role="status">{data.reason}</p>}
    <label>Recovery actor<select aria-label="Simulation recovery actor" value={actor} disabled={busy||['queued','running'].includes(job?.state)} onChange={event=>setActor(event.target.value)}>
      <option value="unknown">Unspecified</option><option value="human_operator">Human operator</option><option value="codex_agent">Codex agent</option>
    </select></label>
    {(data?.records||[]).map((row:any)=><Card className="task-row" key={row.kind+row.capture_id}><div><h3>{row.kind} · {row.capture_id}</h3>
      <p>Original state {row.capture_state} · {row.frames} committed frames · actor {row.recording_actor||'unknown'}</p><p>{row.reason}</p></div>
      <Button disabled={busy||!data.recovery_available||!row.frames||['queued','running'].includes(job?.state)} onClick={()=>recover(row)}>Recover committed frames</Button></Card>)}
    {data&&!data.records?.length&&!error&&<p>No retained simulation captures need saving.</p>}
    {job&&<RecoveryJob job={job}/>}
  </section>;
}

function RecoveryJob({job}:any) {
  return <div><p role="status">Native recovery · {job.job_id} · {job.state}</p>
    {job.error&&<p role="alert">{job.error}</p>}{job.log_tail&&<details><summary>Native recovery error</summary><pre>{job.log_tail}</pre></details>}
    {job.result?.episode_id&&<EpisodePlayback identifier={job.result.episode_id}/>}
    {job.result?.group_episode_id&&<SharedGroupReplay group={job.result}/>}
  </div>;
}
