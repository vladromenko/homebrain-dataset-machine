import {useEffect,useState} from 'react';
import {Button} from '@/components/ui/button';
import {api,lab} from '@/lib/api';

export function Investigations() {
 const [jobs,setJobs]=useState<any[]>([]);const [error,setError]=useState('');
 useEffect(()=>{
  let active=true;
  async function refresh(){
   try{if(!document.hidden){const value=await api(`${lab}/investigations`);if(active)setJobs(value.jobs);}}
   catch(failure){if(active)setError(String(failure));}
  }
  refresh();const timer=setInterval(refresh,2000);
  return()=>{active=false;clearInterval(timer);};
 },[]);
 async function cancel(id:string) {
  try{await api(`${lab}/investigations/${id}/cancel`,{});setJobs((await api(`${lab}/investigations`)).jobs);}
  catch(failure){setError(String(failure));}
 }
 if(!jobs.length)return null;
 return <section className="investigations" aria-label="Background investigations"><h3>Background investigations</h3>
  {error&&<p role="status">{error}</p>}
  {jobs.slice(0,4).map(job=><Investigation key={job.id} job={job} cancel={cancel}/>)}
 </section>;
}

function Investigation({job,cancel}:any) {
 const [detail,setDetail]=useState<any>(null);
 const [error,setError]=useState('');
 const active=['queued','running','cancel_requested'].includes(job.state);
 async function evidence(){try{setDetail(await api(`${lab}/investigations/${job.id}`));}catch(failure){setError(String(failure));}}
 return <article className="investigation"><strong>{job.state.replaceAll('_',' ')}</strong><p>{job.question}</p>
  {job.progress.map((event:any,index:number)=><small key={index}>{event.tool||'Evidence'} · {event.state||'checked'}</small>)}
  {job.answer&&<p className="investigation-answer">{job.answer}</p>}
  {active&&<Button size="sm" variant="outline" disabled={job.state==='cancel_requested'} onClick={()=>cancel(job.id)}>Cancel investigation</Button>}
  {!active&&<Button size="sm" variant="ghost" onClick={evidence}>Full result & evidence · {job.source_count}</Button>}
  {error&&<p role="status">{error}</p>}
  {detail&&<details open><summary>Scoped investigation result</summary><p>{detail.result.answer}</p>
   <pre>{JSON.stringify(detail.result.sources||[],null,2)}</pre></details>}
 </article>;
}
