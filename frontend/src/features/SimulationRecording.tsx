import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { EpisodePlayback } from './EpisodePlayback';
import { SharedGroupReplay } from './SharedEpisodes';

export function SimulationRecording({sim}:any) {
  const [actor,setActor]=useState('unknown'),[category,setCategory]=useState('TECHNICAL');
  const state=sim.state;
  return <div className="simulation-recording"><h3>Native simulation recording</h3>
    <label>Recording actor<select aria-label="Simulation recording actor" value={actor} disabled={state?.recording||state?.finalizing}
      onChange={event=>{setActor(event.target.value);setCategory('TECHNICAL');}}>
      <option value="unknown">Unspecified</option><option value="human_operator">Human operator</option><option value="codex_agent">Codex agent · technical check</option>
    </select></label>
    <label>Episode purpose<select aria-label="Simulation episode purpose" value={category} disabled={state?.recording||state?.finalizing}
      onChange={event=>setCategory(event.target.value)}><option value="TECHNICAL">Technical check · excluded from training</option>
      {actor==='human_operator'&&<option value="HUMAN_DEMONSTRATION">Human demonstration · review required</option>}
    </select></label>
    <Button disabled={!sim.owned||sim.busy||state?.requested_profile||state?.requested_scene||state?.recording||state?.finalizing||state?.save_retry_available||state?.controller==='scripted_expert'}
      onClick={()=>sim.command('record',{actor,capture_class:category})}>Start recording</Button>
    <Button variant="outline" disabled={!sim.owned||sim.busy||!state?.recording} onClick={()=>sim.command('finish')}>Finish and save</Button>
    {state?.save_retry_available&&<Button variant="outline" disabled={!sim.owned||sim.busy} onClick={()=>sim.command('retry_save')}>Retry native save</Button>}
    <p role="status">{state?.finalizing?'Saving through the native LeRobot exporter…':state?.recording?`Recording · ${state.recording_frames} frames · ${state.recording_actor}`:state?.shared_episode?`Saved shared world · ${state.shared_episode.group_episode_id}`:state?.episode?`Saved · ${state.episode}`:'No active simulation recording'}</p>
    {state?.episode&&<EpisodePlayback identifier={state.episode}/>}
    {state?.shared_episode&&<SharedGroupReplay group={state.shared_episode}/>}
    <p>Simulation data requires review. Technical checks do not count as successful task demonstrations.</p>
  </div>;
}
