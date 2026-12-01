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
 const opening=useRef(false),opened=useRef(false),attempts=useRef(0);
 useEffect(()=>{
  const link=taskLink();
  if(opening.current||opened.current||attempts.current>=2||!link||!selected.loaded||!target.loaded||!overview)return;
  const studio=overview.native?.studio?.data||{};
  const explorer=overview.native?.explorer?.data||{};
  const active=studio.recording?.active||studio.teleoperation?.active||explorer.collector?.active||explorer.control?.active;
  if(active){setError('A native operation is active. Finish or stop it before opening the linked task.');return;}
  const retained=[selected.session,...(overview.sessions||[])].find(value=>value?.project_id===link.project&&value.task_id===link.task);
  opening.current=true;attempts.current++;
  Promise.resolve(retained?resume(retained):select({project_id:link.project,task_id:link.task}))
   .then(success=>{opened.current=success===true;})
   .finally(()=>{opening.current=false;});
 },[selected.loaded,target.loaded,overview]);
}
