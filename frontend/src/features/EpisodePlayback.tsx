import { useEffect, useRef, useState } from 'react';
import { api, lab } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';

export function EpisodePlayback({identifier, label='Open saved episode'}:{identifier:string,label?:string}) {
  const [open,setOpen]=useState(false);
  return <><Button variant="outline" onClick={()=>setOpen(true)}>{label}</Button>
    <Dialog open={open} onOpenChange={setOpen}><DialogContent className="evidence-dialog">
      <DialogHeader><DialogTitle>Native episode · read-only replay</DialogTitle></DialogHeader>
      {open&&<EpisodeContent identifier={identifier}/>}
    </DialogContent></Dialog></>;
}

function EpisodeContent({identifier}:{identifier:string}) {
  const [receipt,setReceipt]=useState<any>(null),[sample,setSample]=useState<any>(null),[error,setError]=useState('');
  const [window,setWindow]=useState<any>(null);
  const requested=useRef(0);
  useEffect(()=>{let active=true; api(`${lab}/explorer-episodes/${identifier}`).then(value=>{if(active)setReceipt(value);})
    .catch(failure=>{if(active)setError(String(failure));}); return ()=>{active=false;};},[identifier]);
  async function seek(seconds:number) {
    const request=++requested.current;
    const index=Math.max(0,Math.min(receipt.episode.frames-1,Math.floor(seconds*receipt.provenance.profile.fps)));
    try {
      let range=window;
      if(!range||index<range.offset||index>=range.offset+range.samples.length) {
        range=await api(`${lab}/explorer-episodes/${identifier}/samples?offset=${index}&limit=120`);setWindow(range);
      }
      if(request===requested.current)setSample(range.samples[index-range.offset]);
    } catch(failure) {setError(String(failure));}
  }
  if(!receipt)return <p role="status">{error||'Loading native save receipt…'}</p>;
  const raw=receipt.provenance, hardware=raw.hardware||{}, profile=raw.profile;
  return <div className="native-episodes"><p>{identifier} · {raw.domain==='sim'?'SIMULATION':raw.domain==='real'?'REAL':'FIXTURE / DOMAIN UNKNOWN'} · {hardware.capture_class||raw.category}</p>
    <p>{receipt.episode.frames} frames · native readback {receipt.validation.readback} · actor: {hardware.recording_actor||'unknown'}</p>
    <p>{hardware.training_eligible===false?'Excluded from training · ':''}Outcome: {hardware.task_outcome||raw.outcome}</p>
    <video controls preload="metadata" playsInline style={{width:'100%',maxHeight:'45vh'}} aria-label="Saved native robot camera"
      src={`${lab}/explorer-episodes/${identifier}/video`} onLoadedMetadata={()=>seek(0)} onTimeUpdate={event=>seek(event.currentTarget.currentTime)}
      onError={()=>setError('Native saved camera video could not be opened.')}/>
    {sample&&<Sample sample={sample} profile={profile}/>}{error&&<p role="alert">{error}</p>}
  </div>;
}

function Sample({sample,profile}:any) {
  return <><p>Frame {sample.frame_index} · source time {sample.observation_timestamp_ns} ns · {sample.clock_domain}</p>
    <p>Applied values are the command in force at this observation; the requested target is submitted for the next simulation step.</p>
    <table><thead><tr><th>Channel / unit</th><th>Requested</th><th>Applied</th></tr></thead>
      <tbody>{profile.channels.map((name:string,index:number)=><tr key={name}><td>{name} / {profile.units[index]}</td>
        <td>{number(sample.action?.[index])}</td><td>{number(sample.applied_command?.[index])}</td></tr>)}</tbody></table>
    <p>Observation source: {sample.measured_response_kind}</p>
    <table><thead><tr><th>State channel</th><th>Value</th></tr></thead><tbody>
      {(profile.state_channels||profile.channels).map((name:string,index:number)=><tr key={name}><td>{name} / {(profile.state_units||profile.units)[index]}</td>
        <td>{number(sample['observation.state']?.[index])}</td></tr>)}</tbody></table>
  </>;
}

function number(value:any) {return typeof value==='number'?value.toFixed(4):'unavailable';}
