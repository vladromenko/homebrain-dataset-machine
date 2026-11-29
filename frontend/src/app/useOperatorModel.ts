import {useEffect,useState} from 'react';
import {api,lab,type Task} from '@/lib/api';
import {useControl} from '@/features/useControl';
import {useOperatorPage} from './useOperatorPage';
import {useViewContext} from './useViewContext';
import {useAction,useOverview,useSession,useTasks,useTaskCard} from './useWorkspace';

export function useOperatorModel() {
 const [page,setPage]=useOperatorPage(); const [chat,setChat]=useState(false);
 const [project,setProject]=useState('demonstrations');const [group,setGroup]=useState('');
 const [projectHome,setProjectHome]=useState(true);
 const [view,setView]=useState<any>({robot_id:'so101',camera_role:'top',route:'Robots'});
 const data=useOverview();const selected=useSession();const target=useSession('homebrain-control-session','homebrain-control-session');
 const {session,setSession}=selected;const task=useTaskCard(session);const tasks=useTasks(project,group);
 const viewContext=useViewContext({view,setView,page,session,projectHome,project});
 const owner=target.session||session;
 const projectOperator=session?.project_state.operator as any;
 const projectTarget=projectOperator?.phase_authority?.control_target;
 const projectInput=page==='Projects'&&!projectHome&&owner?.session_id===session?.session_id&&(!projectOperator||projectTarget===owner?.robot_id);
 const control=useControl(projectInput||(page==='Robots'&&view.route!=='Simulation'&&view.section!=='sensors'&&view.robot_id===owner?.robot_id)?owner:null);
 const actions=useAction(session,setSession,data.setError,'homebrain-session',control.ready);
 const controlActions=useAction(target.session,target.setSession,data.setError,'homebrain-control-session',control.ready);
 useEffect(()=>{if(session)setProject(session.project_id==='manual-control'?'demonstrations':session.project_id);},[session?.project_id]);
 async function select(card:Task) {
  control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');
  setView({robot_id:card.robot_id,camera_role:card.robot_id==='so101'?'top':'front',route:'Projects',section:'task'});
  try {selected.retain(await api(`${lab}/select`,{project_id:project,task_id:card.task_id}));setProjectHome(false);}catch(error){data.setError(String(error));}
 }
 function retainControl(value:any) {
  target.retain(value);if(!value.project_state.control_only)selected.retain(value);
 }
 function onPage(value:string) {
  control.clearInputs();if(!['Projects','Robots'].includes(value))control.clear();
  setView((old:any)=>({...old,route:value,section:value==='Robots'?'control':undefined}));if(value==='Robots')setChat(false);setPage(value);
  if(value==='Projects')setProjectHome(true);
 }
 return {page,setPage,chat,setChat,project,group,setGroup,setProject,view,setView,viewContext,data,selected,session,setSession,task,tasks,projectHome,
  control,actions,controlActions,owner,controlSession:target.session,retainControl,select,onPage,overview:data.overview,retain:(value:any)=>{selected.retain(value);setProjectHome(false);},
  clearControl:()=>{control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');},
  openTask:()=>revealTask({control,target,session,setProjectHome,setPage}),onControlView:()=>{}};
}

function revealTask({control,target,session,setProjectHome,setPage}:any) {
 control.clearInputs();
 if(target.session && target.session.session_id!==session?.session_id) {
  control.clear();target.setSession(null);localStorage.removeItem('homebrain-control-session');
 }
 setProjectHome(false);setPage('Projects');
}
