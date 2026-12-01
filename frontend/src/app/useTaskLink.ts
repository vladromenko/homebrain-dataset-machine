import {useEffect,useRef} from 'react';

export function taskLink(search=location.search) {
 const query=new URLSearchParams(search);
 const project=query.get('project'),task=query.get('task');
 return ['smart-swarm','demonstrations'].includes(project||'')&&task&&/^[a-z][a-z0-9-]{1,120}$/.test(task)?{project,task}:null;
}

export function rememberTaskLink(snapshot:any) {
 const query=new URLSearchParams(location.search);
 ['project','task'].forEach(key=>query.delete(key));
 if(['smart-swarm','demonstrations'].includes(snapshot.project_id)){
  query.set('project',snapshot.project_id);query.set('task',snapshot.task_id);
 }
 const search=query.toString();history.replaceState(history.state,'',location.pathname+(search?'?'+search:'')+location.hash);
}

export function useTaskLink({selected,target,overview,select,resume,setError}:any) {
 const retry=useRef({key:'',opening:false,opened:false,after:0});
 useEffect(()=>{
  const link=taskLink();
  if(!link||!selected.loaded||!target.loaded||!overview)return;
  const key=link.project+'/'+link.task;
  if(retry.current.key!==key)retry.current={key,opening:false,opened:false,after:0};
  const state=retry.current;
  if(state.opening||state.opened||Date.now()<state.after)return;
  const studio=overview.native?.studio?.data||{};
  const explorer=overview.native?.explorer?.data||{};
  const active=studio.recording?.active||studio.teleoperation?.active||explorer.collector?.active||explorer.control?.active;
  const retained=[selected.session,...(overview.sessions||[])].find(value=>value?.project_id===link.project&&value.task_id===link.task);
  if(active&&!retained){setError('A native operation is active. Finish or stop it before opening a different linked task.');return;}
  state.opening=true;
  Promise.resolve(retained?resume(retained):select({project_id:link.project,task_id:link.task}))
   .then(success=>{state.opened=success===true;})
   .catch(error=>setError(String(error)))
   .finally(()=>{state.opening=false;state.after=Date.now()+2000;});
 },[selected.loaded,target.loaded,overview]);
}
