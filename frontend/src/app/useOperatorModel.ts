import {useEffect,useRef,useState} from 'react';
import {api,lab,type Task} from '@/lib/api';
import {controlConnected} from '@/features/Workspace';
import {useControl} from '@/features/useControl';
import {useOperatorPage} from './useOperatorPage';
import {useViewContext} from './useViewContext';
import {useAction,useOverview,useSession,useTasks,useTaskCard} from './useWorkspace';
import {taskLink,useTaskLink,rememberTaskLink} from './useTaskLink';
import {blocksNewControl} from '@/features/controlSession';

export function useOperatorModel() {
 const [page,setPage]=useOperatorPage(); const [chat,setChat]=useState(false);
 const [project,setProject]=useState(()=>taskLink()?.project||'demonstrations');const [group,setGroup]=useState(()=>project==='smart-swarm'?'motor_development':'');
 const [projectHome,setProjectHome]=useState(true);
 const data=useOverview();const selected=useSession();const target=useSession('homebrain-control-session','homebrain-control-session');
 const [view,setView]=useRestoredView(selected,target);
 const {session,setSession}=selected;const task=useTaskCard(session);const tasks=useTasks(project,group);
 const viewContext=useViewContext({view,setView,page,session,projectHome,project});
 const owner=target.session||session;
 const control=useControl((!owner||controlConnected(owner))&&((page==='Projects'&&!projectHome&&owner?.session_id===session?.session_id)||(page==='Robots'&&view.route!=='Simulation'&&view.section!=='sensors'&&view.robot_id===owner?.robot_id))?owner:null);
 const actions=useAction(session,setSession,data.setError,'homebrain-session',control.ready);
 const controlActions=useAction(target.session,target.setSession,data.setError,'homebrain-control-session',control.ready);
 const routing=useRef<any>(null);routing.current={control,target,selected,setView,setProjectHome,setPage,setError:data.setError};
 useEffect(()=>{if(session)setProject(session.project_id==='manual-control'?'demonstrations':session.project_id);},[session?.project_id]);
 async function select(card:Task) {
  try {
   const snapshot=await api<any>(`${lab}/select`,{project_id:card.project_id||project,task_id:card.task_id});
   activateTask(routing.current,snapshot);return true;
  }catch(error){data.setError(String(error));return false;}
 }
 function retainControl(value:any) {
  target.retain(value);if(!value.project_state.control_only)selected.retain(value);
 }
 function onPage(value:string) {
  control.clearInputs();if(!['Projects','Robots'].includes(value))control.clear();
  setView((old:any)=>({...old,route:value,section:value==='Robots'?'control':undefined}));if(value==='Robots')setChat(false);setPage(value);
  if(value==='Projects')setProjectHome(true);
 }
 useTaskLink({selected,target,overview:data.overview,select,resume:(value:any)=>resumeTask(routing,value),setError:data.setError});
 return {page,setPage,chat,setChat,project,group,setGroup,setProject,view,setView,viewContext,data,selected,session,setSession,task,tasks,projectHome,
  control,actions,controlActions,owner,controlSession:target.session,retainControl,select,onPage,overview:data.overview,retain:(value:any)=>resumeTask(routing,value),
  clearControl:()=>{control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');},
  openTask:()=>revealTask({control,target,session,setProjectHome,setPage}),onControlView:()=>{}};
}

async function resumeTask(routing:any,value:any) {
 try {
  if(!value?.session_id)throw new Error('Choose a retained session before resuming.');
  const snapshot=await api<any>(`${lab}/sessions/${value.session_id}`);
  if(snapshot.session_id!==value.session_id||snapshot.project_id!==value.project_id||snapshot.task_id!==value.task_id)
   throw new Error('The retained session changed. Refresh the project before resuming.');
  activateTask(routing.current,snapshot);return true;
 }catch(error){routing.current.setError(String(error));return false;}
}

function activateTask({control,target,selected,setView,setProjectHome,setPage,setError}:any,snapshot:any) {
 const previous=target.session;
 if(previous&&previous.session_id!==snapshot.session_id&&blocksNewControl(previous))
  throw new Error('A different native control session is active or unresolved. Stop or reconcile it before opening this task.');
 control.clearInputs();
 if(previous?.session_id!==snapshot.session_id){
  control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');
 }else target.retain(snapshot);
 selected.retain(snapshot);rememberTaskLink(snapshot);
 setView({robot_id:snapshot.robot_id,camera_role:snapshot.robot_id==='so101'?'top':'front',route:'Projects',section:'task'});
 setProjectHome(false);setPage('Projects');setError('');
}

function revealTask({control,target,session,setProjectHome,setPage}:any) {
 control.clearInputs();
 if(target.session && target.session.session_id!==session?.session_id) {
  control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');
 }
 setProjectHome(false);setPage('Projects');
}

function useRestoredView(selected:any,target:any) {
 const [view,update]=useState<any>(()=>savedRobotView()||{robot_id:'so101',camera_role:'top',route:'Robots',section:'control'});
 const decided=useRef(Boolean(savedRobotView()));
 function setView(value:any) {
  decided.current=true;
  update((old:any)=>{const next=typeof value==='function'?value(old):value;saveRobotView(next);return next;});
 }
 useEffect(()=>{
  if(decided.current||!selected.loaded||!target.loaded)return;
  decided.current=true;const retained=target.session||selected.session;
  if(!retained)return;
  const next={robot_id:retained.robot_id,camera_role:retained.robot_id==='so101'?'top':'front',route:'Robots',section:'control'};
  saveRobotView(next);update(next);
 },[selected.loaded,target.loaded,selected.session?.session_id,target.session?.session_id]);
 return [view,setView] as const;
}

function savedRobotView() {
 try {
  const value=JSON.parse(localStorage.getItem('homebrain-robot-view')||'null');
  if(!value||!['so101','rosmaster','tank'].includes(value.robot_id))return null;
  const role=value.robot_id==='so101'&&['top','wrist'].includes(value.camera_role)?value.camera_role:value.robot_id==='so101'?'top':'front';
  return {robot_id:value.robot_id,camera_role:role,route:'Robots',section:'control'};
 }catch{return null;}
}

function saveRobotView(view:any) {
 if(!['Robots','Projects'].includes(view.route)||!['so101','rosmaster','tank'].includes(view.robot_id))return;
 try{localStorage.setItem('homebrain-robot-view',JSON.stringify({robot_id:view.robot_id,camera_role:view.camera_role}));}catch{}
}
