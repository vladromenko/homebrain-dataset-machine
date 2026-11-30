import {useEffect,useState} from 'react';
import {CameraTile} from '@/components/CameraTile';
import {Button} from '@/components/ui/button';
import {api,lab} from '@/lib/api';
import {blocked} from './projectActions';

export function StationScreen() {
 const [state,setState]=useState<any>(null),[error,setError]=useState(''),[view,setView]=useState<string|null>(null);
 useEffect(()=>{
  let active=true,pending=false;
  const refresh=async()=>{if(pending||document.hidden)return;pending=true;
   try{const value=await api(`${lab}/station`);if(active){setState(value);setError('');}}
   catch(failure){if(active)setError(String(failure));}finally{pending=false;}};
  refresh();const timer=setInterval(refresh,2000);return()=>{active=false;clearInterval(timer);};
 },[]);
 const session=state?.session,robot=view||session?.robot_id||'so101';
 const recording=session?.robot_id===robot?(session.recording.state||session.recording.phase||(session.recording.recording?'recording':'not recording')):'not recording';
 async function stop() {
  try{await api(`${lab}/stop/${robot}`,{});}catch(failure){setError(String(failure));}
 }
 return <main className="station-screen" aria-label="Homebrain station observer">
  <header><div><strong>Homebrain station</strong><small>Observer · no control owner</small></div>
   <nav aria-label="Observed robot">{['so101','rosmaster','tank'].map(id=><Button key={id} variant={robot===id?'secondary':'ghost'} onClick={()=>setView(id)}>{id.toUpperCase()}</Button>)}</nav>
   <Button variant="destructive" className="station-stop" onClick={stop}>STOP {robot.toUpperCase()}</Button></header>
  {error&&<p role="alert" className="notice error">{error}</p>}
  <div className={`station-cameras ${robot==='so101'?'station-two-views':''}`}>
   <CameraTile robot={robot} role={robot==='so101'?'top':'front'} refreshMs={250} recordingState={recording}/>
   {robot==='so101'&&<CameraTile robot={robot} role="wrist" refreshMs={250} recordingState={recording}/>}</div>
  <StationTask session={session} robot={robot} overview={error?null:state?.overview} stale={!!error}/>
  <footer><a href="/lab">Open operator workspace</a><span>{error?'Status unavailable · last received task retained':state?.observed_at?`Status ${new Date(state.observed_at*1000).toLocaleTimeString('en-GB')} · refresh 2 s`:'Waiting for native state'}</span></footer>
 </main>;
}

function StationTask({session,robot,overview,stale}:any) {
 const operator=session?.project_state.operator,recommended=operator?.recommended_action?.action?operator.recommended_action:null;
 const native=overview?.robots.find((item:any)=>item.robot_id===robot);
 const reason=recommended?blocked(session,recommended.action,{},false):null;
 return <section className="station-task" aria-label="Current station task"><div>
  <strong>{session?.task_id||'No task selected'}</strong><span>{session?`${stale?'Last received: ':''}${session.project_id} · ${session.state.replaceAll('_',' ')} · ${session.recording.state||session.recording.phase||'not recording'}`:'Choose a task in the operator workspace.'}</span>
  <p>{recommended?`Next: ${recommended.label||recommended.action.replaceAll('_',' ')}. ${reason||recommended.blocked_reason||''}`:session?.instruction||'Connect using the Mac entry or pair your phone/tablet.'}</p>
 </div><div className="station-readiness"><strong>{robot.toUpperCase()}</strong><span>{native?.state==='available'?'Native service connected':'Native service unavailable'}</span>
  {session?.blockers?.length>0&&<p>{session.blockers.join(' · ')}</p>}</div></section>;
}
