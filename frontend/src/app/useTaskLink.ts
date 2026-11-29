import {useEffect,useRef} from 'react';

export function taskLink(search=location.search) {
 const query=new URLSearchParams(search);
 const project=query.get('project'),task=query.get('task');
 return project==='smart-swarm'&&task&&/^[a-z][a-z0-9-]{1,120}$/.test(task)?{project,task}:null;
}

export function rememberTaskLink(snapshot:any) {
 const query=new URLSearchParams(location.search);
 ['project','task'].forEach(key=>query.delete(key));
 if(snapshot.project_id==='smart-swarm'){
  query.set('project',snapshot.project_id);query.set('task',snapshot.task_id);
 }
 const search=query.toString();history.replaceState(history.state,'',location.pathname+(search?'?'+search:'')+location.hash);
}

export function useTaskLink({selected,target,overview,select,setError}:any) {
 const opened=useRef(false);
 useEffect(()=>{
  const link=taskLink();
  if(opened.current||!link||!selected.loaded||!target.loaded||!overview)return;
  opened.current=true;
  const studio=overview.native?.studio?.data||{};
  const explorer=overview.native?.explorer?.data||{};
  const active=studio.recording?.active||studio.teleoperation?.active||explorer.collector?.active||explorer.control?.active;
  if(active){setError('A native operation is active. Finish or stop it before opening the linked task.');return;}
  select({project_id:link.project,task_id:link.task});
 },[selected.loaded,target.loaded,overview]);
}
