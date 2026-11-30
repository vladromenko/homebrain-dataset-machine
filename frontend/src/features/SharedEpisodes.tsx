import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';
import {Card} from '@/components/ui/card';
import {EpisodePlayback} from './EpisodePlayback';

export function SharedGroupReplay({group}:any) {
  return <Card className="task-row shared-episode"><div><h3>Shared world · {group.group_episode_id}</h3>
    <p>{group.state} · {group.frames||0} frames per robot · {group.fps||20} FPS · {group.recording_actor||'unknown'}</p>
    <p>World {group.simulation_world_id} · timeline {group.timeline_id}</p>
    <p>{group.capture_class} · task outcome {group.task_outcome||'unknown'} · excluded from training</p>
    {group.reason&&<p role="alert">{group.reason}</p>}
    <div className="robot-tabs">{Object.entries(group.native_episodes||{}).map(([name,id])=>
      <EpisodePlayback key={name} identifier={String(id)} label={`Replay ${name.toUpperCase()} camera`}/>)}</div>
  </div></Card>;
}

export function SharedRecordings() {
  const [groups,setGroups]=useState<any[]>([]),[error,setError]=useState('');
  useEffect(()=>{
    const load=()=>api(`${lab}/explorer-shared-episodes`).then(value=>setGroups(value.records||[])).catch(value=>setError(String(value)));
    load();window.addEventListener('homebrain-native-catalog-refresh',load);
    return()=>window.removeEventListener('homebrain-native-catalog-refresh',load);
  },[]);
  return <section><h2>Shared simulation episodes</h2>
    {error&&<p role="alert">{error}</p>}{groups.map(group=><SharedGroupReplay key={group.group_episode_id} group={group}/>)}
    {!groups.length&&!error&&<p>No saved shared simulation groups.</p>}
  </section>;
}
