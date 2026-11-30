import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';
import {Button} from '@/components/ui/button';
import {Dialog,DialogContent,DialogHeader,DialogTitle} from '@/components/ui/dialog';

export function StudioPlayback({dataset,identifier}:{dataset:string,identifier:string}) {
 const [open,setOpen]=useState(false);
 return <><Button variant="outline" onClick={()=>setOpen(true)}>Review saved frames</Button>
  <Dialog open={open} onOpenChange={setOpen}><DialogContent className="evidence-dialog">
   <DialogHeader><DialogTitle>Studio episode · read-only replay</DialogTitle></DialogHeader>
   {open&&<StudioFrames {...{dataset,identifier}}/>}
  </DialogContent></Dialog></>;
}

function StudioFrames({dataset,identifier}:{dataset:string,identifier:string}) {
 const [record,setRecord]=useState<any>(null),[error,setError]=useState('');
 const [position,setPosition]=useState(0),[playing,setPlaying]=useState(false);
 useEffect(()=>{const abort=new AbortController();api(`${lab}/studio-episodes/${dataset}/${identifier}`,undefined,abort.signal)
  .then(setRecord).catch(e=>{if(!abort.signal.aborted)setError(String(e));});return()=>abort.abort();},[dataset,identifier]);
 useNativeFrameClock(record,position,setPosition,playing,setPlaying);
 if(!record)return <p role="status">{error||'Reading original Studio frames…'}</p>;
 const frames=record.frames||[],frame=frames[position],metadata=record.metadata||{};
 if(!frame)return <p role="status">No committed native frames are available.</p>;
 const seek=(index:number)=>{setPlaying(false);setPosition(index);};
 return <div className="native-episodes"><p>{identifier} · {record.storage} · {metadata.status} · {frames.length} native frames</p>
  <p>Actor: {metadata.recording_actor||'unknown'} · {metadata.recording_protocol||metadata.source} ·
   {record.storage==='quarantine'||metadata.training_demonstration===false?' Excluded from training':' Admission remains a separate review'}</p>
  <p role="status">Frame {position+1} / {frames.length} · original source time {frame.timestamp_ns} ns</p>
  <div className="camera-grid" style={{gridTemplateColumns:Object.keys(frame.cameras||{}).length===1?'1fr':undefined}}>{Object.entries<any>(frame.cameras||{}).map(([role,camera])=><figure key={role}>
   <img alt={`Saved Studio ${role} camera`} style={{width:'100%'}} onError={()=>setError('Original native camera frame could not be opened.')}
    src={`${lab}/studio-media/${dataset}/${record.storage}/${identifier}/${camera.path}`}/><figcaption>{role} · camera sequence {camera.sequence} · {camera.reused?'reused':'original sample'}</figcaption>
  </figure>)}</div>
  <label>Saved Studio frame<input type="range" min={0} max={frames.length-1} value={position} onChange={e=>seek(Number(e.target.value))}/></label>
  <div className="robot-tabs"><Button variant="outline" disabled={!position} onClick={()=>seek(position-1)}>Previous frame</Button>
   <Button variant="outline" onClick={()=>{if(position===frames.length-1)setPosition(0);setPlaying(!playing);}}>{playing?'Pause saved frames':'Play saved frames'}</Button>
   <Button variant="outline" disabled={position===frames.length-1} onClick={()=>seek(position+1)}>Next frame</Button></div>
  <details><summary>Native measured state and actions</summary><pre style={{maxHeight:'20rem',overflow:'auto'}}>
   {JSON.stringify(Object.fromEntries(Object.entries(frame).filter(([key])=>key!=='cameras')),null,2)}</pre></details>
  {error&&<p role="alert">{error}</p>}
 </div>;
}

function useNativeFrameClock(record:any,position:number,setPosition:(n:number)=>void,playing:boolean,setPlaying:(b:boolean)=>void) {
 useEffect(()=>{
  if(!playing||!record)return;
  const next=record.frames[position+1];
  if(!next){setPlaying(false);return;}
  const gap=(next.timestamp_ns-record.frames[position].timestamp_ns)/1e6;
  if(!Number.isFinite(gap)||gap<0||gap>2_147_483_647){setPlaying(false);return;}
  const timer=window.setTimeout(()=>setPosition(position+1),Math.max(1,gap));
  return()=>window.clearTimeout(timer);
 },[record,position,playing,setPosition,setPlaying]);
}
