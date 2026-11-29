import {useState} from 'react';
import {api,lab} from '@/lib/api';
import {Card} from '@/components/ui/card';
import {Button} from '@/components/ui/button';
import {Badge} from '@/components/ui/badge';

const activeStates=['running','initialized','queued','starting','waiting_resources','unknown'];

export function JobRunControls({runs,recipes,eligibility,onResume,onResult}:any) {
 const [pending,setPending]=useState<string|null>(null);
 async function cancel(run:any) {
  if(pending)return;
  setPending(run.run_id);
  try {const result=await api(`${lab}/project-jobs/runs/${run.run_id}/cancel`,{});onResult(`${run.run_id}: ${result.status}. ${result.meaning}`);}
  catch(error){onResult(String(error));}
  finally {setPending(null);}
 }
 return <><div className="list-heading"><h2>Owned project runs</h2><span>Checkpoint and native reservation readbacks</span></div>
  {!runs.length&&<p className="muted">No owned project runs have been reported.</p>}
  {runs.map((run:any)=>{const recipe=recipes.find((row:any)=>row.id===run.recipe_id);const corpus=eligibility?.[run.recipe_id];
   const compatible=!!recipe&&corpus?.eligible&&corpus?.corpus_sha256===run.corpus_sha256;
   return <Card className="task-row" key={run.run_id}><div><h3>{run.run_id}</h3><Badge variant="outline">{run.status}</Badge>
    {run.technical_only&&<Badge variant="outline">Technical only</Badge>}<JobRunProgress run={run}/>
    <small>{run.resume_reason||(!compatible?'Resume waits for the same admitted corpus and recipe.':'Compatible checkpoint; review before resuming.')}</small>
    {run.cancellation_requested&&<p>Cancellation requested; waiting for the worker’s saved acknowledgement.</p>}</div>
    <div className="button-row"><Button variant="outline" disabled={!run.resumable||!compatible||!!pending} onClick={()=>onResume({...recipe,eligibility:corpus,resume_run_id:run.run_id})}>Review resume</Button>
    <Button variant="outline" disabled={!activeStates.includes(run.status)||run.cancellation_requested||!!pending} onClick={()=>cancel(run)}>{pending===run.run_id?'Requesting cancellation…':'Cancel job'}</Button></div></Card>;
  })}</>;
}

function JobRunProgress({run}:any) {
 const progress=run.progress||{};
 const variants=progress.models&&!Array.isArray(progress.models)?Object.entries(progress.models):[];
 return <><p>{progress.optimizer_updates!=null?`${progress.optimizer_updates} optimizer updates`:'Saved progress readback'}
  {progress.total_update_budget!=null?` / ${progress.total_update_budget} total`:''} · {Math.round(progress.elapsed_s||0)} seconds elapsed.</p>
  {variants.map(([name,value]:any)=><p key={name}>{name}: {value.opportunities||0} / {progress.total_opportunities_per_model||'?'} opportunities · {value.coverage?.unique_samples||0} unique samples.</p>)}
  <small>{run.reservation_authority}</small></>;
}
