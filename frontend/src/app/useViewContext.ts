import {useEffect,useMemo,useRef} from 'react';
import {api,lab} from '@/lib/api';

function derive({view,page,session,projectHome,project}:any) {
 const projectTask=page==='Projects'&&!projectHome&&session;
 const robot=projectTask&&view.route!=='Projects'?session.robot_id:view.robot_id;
 const scoped=projectTask||(page==='Robots'&&session?.robot_id===robot&&session?.project_id==='demonstrations');
 const route=page==='Robots'&&view.route==='Simulation'?'Simulation':page;
 const role=robot==='so101'&&['top','wrist'].includes(view.camera_role)?view.camera_role:robot==='so101'?'top':'front';
 const projectId=route!=='Simulation'&&scoped&&['demonstrations','smart-swarm'].includes(session.project_id)?session.project_id:page==='Projects'?project:null;
 return {contract_version:'homebrain.lab.v1',robot_id:robot,camera_role:role,route,
  domain:route==='Simulation'?'simulation':'physical',section:page==='Projects'?(projectTask?'task':'overview'):page==='Robots'?view.section||null:'overview',
  project_id:projectId,task_id:scoped&&projectId?session.task_id:null,frame_ref:null};
}

export function useViewContext(props:any) {
 const viewer=useRef(crypto.randomUUID().replaceAll('-',''));
 const version=useRef({key:'',value:0});
 const context=derive(props);const key=JSON.stringify(context);
 if(version.current.key!==key)version.current={key,value:version.current.value+1};
 const value=useMemo(()=>({...context,viewer_id:viewer.current,view_version:version.current.value}),[key]);
 useEffect(()=>{
  const selected=(event:Event)=>props.setView((old:any)=>({...old,...(event as CustomEvent).detail,route:props.page,section:props.page==='Projects'?'task':old.section}));
  window.addEventListener('homebrain-camera-selected',selected);
  return()=>window.removeEventListener('homebrain-camera-selected',selected);
 },[props.page]);
 useEffect(()=>{
  const abort=new AbortController();let pending=false;
  async function publish(){if(pending||document.hidden)return;pending=true;
   try{await api(`${lab}/view-context`,value,abort.signal);}catch{}finally{pending=false;}}
  publish();const timer=setInterval(publish,5000);
  return()=>{abort.abort();clearInterval(timer);};
 },[value]);
 return value;
}
