import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';
import {Button} from '@/components/ui/button';

export function RecordingDataset({value,onChange,disabled=false,bound}:any) {
 const [catalog,setCatalog]=useState<any[]>([]);
 const [error,setError]=useState('');
 const [refresh,setRefresh]=useState(0);
 useEffect(()=>{
  let active=true;
  api(`${lab}/so101/datasets`).then(data=>{if(active){setCatalog(data.datasets);setError('');}})
   .catch(failure=>{if(active)setError(String(failure));});
  return ()=>{active=false;};
 },[refresh]);
 const selected=bound?.dataset_id||value?.dataset_id||(value?.name!==undefined?'new':'');
 const dataset=bound||catalog.find(row=>row.dataset_id===selected);
 return <section aria-label="SO101 recording dataset" className="recording-dataset">
  <label>Recording dataset<select aria-label="Recording dataset" disabled={disabled} value={selected}
   onChange={event=>onChange(event.target.value==='new'?{name:'',camera_mode:'two_camera'}:
    event.target.value?{dataset_id:event.target.value}:undefined)}>
   <option value="">Use the current development dataset</option>
   {bound&&!catalog.some(row=>row.dataset_id===bound.dataset_id)&&<option value={bound.dataset_id}>{bound.name||bound.dataset_id}</option>}
   {catalog.map(row=><option key={row.dataset_id} value={row.dataset_id}>{row.name} · {row.camera_mode==='wrist_only'?'Wrist only':'Two cameras'} · {row.episodes||0} episodes</option>)}
   <option value="new">Create a new dataset</option>
  </select></label>
  {selected==='new'&&<><label>Dataset name<input aria-label="Dataset name" maxLength={200} value={value.name}
   disabled={disabled} onChange={event=>onChange({...value,name:event.target.value})}/></label>
   <label>Recording cameras<select aria-label="Recording cameras" value={value.camera_mode} disabled={disabled}
    onChange={event=>onChange({...value,camera_mode:event.target.value})}><option value="two_camera">Workspace and wrist</option><option value="wrist_only">Wrist only</option></select></label>
   <p>The dataset is created when you prepare this recording. It uses the selected native cameras.</p></>}
  {dataset&&<p>{[dataset.name,dataset.task,dataset.dataset_id].filter(Boolean).join(' · ')}</p>}
  {dataset?.recording_protocol&&<p>Physical leader · {dataset.recording_protocol}</p>}
  {error&&<p role="status">{error} <Button variant="ghost" onClick={()=>setRefresh(n=>n+1)}>Refresh datasets</Button></p>}
 </section>;
}
