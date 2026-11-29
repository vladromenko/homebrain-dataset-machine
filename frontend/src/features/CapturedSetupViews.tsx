import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';

export function CapturedSetupViews({revision}:any) {
 const [state,setState]=useState<any>(null),[error,setError]=useState('');
 const missing=missingEntries(state?.missing_views);
 useEffect(()=>{
  const abort=new AbortController();let pending=false;
  async function refresh() {
   if(pending)return;pending=true;
   try{const result=await api(`${lab}/setup-views?project_id=smart-swarm`,undefined,abort.signal);if(!abort.signal.aborted){setState(result);setError('');}}
   catch(failure){if(!abort.signal.aborted)setError(String(failure));}finally{pending=false;}
  }
  refresh();window.addEventListener('homebrain-capture-changed',refresh);window.addEventListener('homebrain-setup-views-changed',refresh);
  return()=>{abort.abort();window.removeEventListener('homebrain-capture-changed',refresh);window.removeEventListener('homebrain-setup-views-changed',refresh);};
 },[revision]);
 return <details className="captured-setup-views"><summary>Captured setup views{state?` · ${state.views.length} saved${missing.length?` · ${missing.length} missing`:''}`:''}</summary>
  <p>Saved scene references for operator setup. Compare them with the current native camera views.</p>
  {error&&<p role="status">Captured references could not be refreshed: {error}</p>}
  {state?.geometry_requires_recheck&&<p role="status">Camera geometry needs recheck. Capture and confirm current station views before the relevant collection task.</p>}
  {state&&!state.current_boot&&<p>Historical capture from an earlier Homebrain boot. It does not qualify the current station.</p>}
  {state?.views.length===0&&<p>No saved setup views are available.</p>}
  <div className="captured-setup-grid">{state?.views.map((view:any,index:number)=><SetupView key={`${view.robot_id}/${view.role}/${index}`} view={view} currentBoot={state.current_boot}/>)}</div>
  {missing.length>0&&<div><strong>Missing setup references</strong><ul>{missing.map((view:string,index:number)=><li key={index}>{view}</li>)}</ul></div>}
  {state?.receipt_sha256&&<small>Capture receipt {state.receipt_sha256.slice(0,12)} · operator setup reference</small>}
 </details>;
}

function SetupView({view,currentBoot}:any) {
 const url=setupUrl(view.url);
 return <figure><figcaption><strong>{view.robot_id.toUpperCase()} · {view.role}</strong>
  <span>Captured reference · {currentBoot?'current boot':'historical'}</span></figcaption>
  {url?<img src={url} loading="lazy" alt={`Captured ${view.robot_id.toUpperCase()} ${view.role} setup reference`}/>:<p>Saved image URL is unavailable.</p>}
  <p><time>{captureTime(view.captured_at)}</time> · {typeof view.source_age_ms==='number'?`${Math.round(view.source_age_ms)} ms source age at capture`:'Source age at capture unavailable'}</p>
  <p>{view.source||'Native capture source not reported'}</p>
 </figure>;
}

function setupUrl(value:string) {
 try{const url=new URL(value,location.origin);return url.origin===location.origin?url.pathname+url.search:null;}catch{return null;}
}

function captureTime(value:any) {
 if(value==null)return 'Capture time unavailable';
 const date=new Date(typeof value==='number'?value*1000:value);
 return Number.isNaN(date.getTime())?'Capture time unavailable':date.toLocaleString('en-GB');
}

function missingView(value:any) {
 if(typeof value==='string')return value;
 return [value.robot_id?.toUpperCase(),value.role,value.reason||value.error].filter(Boolean).join(' · ')||'Required view not captured';
}

function missingEntries(value:any):string[] {
 if(Array.isArray(value))return value.map(missingView);
 if(!value||typeof value!=='object')return [];
 return Object.entries(value).map(([name,reason])=>`${name} · ${missingView(reason)}`);
}
