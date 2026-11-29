import {Bot,ChevronLeft,Radio,ShieldCheck,Square} from 'lucide-react';
import {Button} from '@/components/ui/button';
import {Badge} from '@/components/ui/badge';
import {api,lab} from '@/lib/api';
import {Workspace} from '@/features/Workspace';
import {Assistant} from '@/features/Assistant';
import {RobotViews} from '@/features/RobotViews';
import {Advisories} from '@/features/Advisories';
import {Records} from '@/features/Records';
import {Projects,SettingsView,Navigation} from './Navigation';
import {BuildStatus} from './BuildStatus';
import {useOperatorModel} from './useOperatorModel';
import {StationScreen} from '@/features/StationScreen';

export function App() {
 return location.pathname.startsWith('/station')?<StationScreen/>:<OperatorApp/>;
}

function OperatorApp() {
 const model=useOperatorModel();
 return <div className={`app-shell ${model.chat?'with-chat':''}`}>
  <Navigation page={model.page} connected={!!model.overview} onPage={model.onPage}/>
  <div className="app-body"><Header {...model}/>
   <Notice message={model.data.error||model.tasks.error||model.selected.error} dismiss={()=>model.data.setError('')}/>
   <Advisories/><main><Page {...model}/></main><Footer/>
  </div><div className={model.chat?'assistant-slot':'assistant-slot assistant-hidden'}>
   <Assistant session={model.session} controlSession={model.controlSession} viewContext={model.viewContext} onClose={()=>model.setChat(false)}/>
  </div>
 </div>;
}

function Header({page,session,owner,view,control,chat,setChat,data}:any) {
 const target=['enabled','starting','recording'].includes(owner?.state)?owner.robot_id:page==='Robots'?view.robot_id:session?.robot_id||view.robot_id;
 async function stop(all=false) {
  if(all||target===owner?.robot_id)control.clear();
  window.dispatchEvent(new Event('homebrain-stop-simulation'));
  const robots=all?['so101','tank','rosmaster']:[target];
  const results=await Promise.allSettled(robots.map((robot:string)=>api(`${lab}/stop/${robot}`,{})));
  const errors=results.flatMap((result:any,index:number)=>result.status==='rejected'?[`${robots[index].toUpperCase()}: ${result.reason}`]:[]);
  if(errors.length)data.setError(errors.join(' · '));
 }
 return <header className="topbar"><div><span className="breadcrumb">Workspace</span><span>/</span><strong>{page}</strong></div><div>
  <Badge variant="outline"><Radio size={11}/> LOCAL</Badge>
  <Button variant="ghost" size="icon" aria-label="Toggle assistant" onClick={()=>{control.clearInputs();setChat(!chat);}}><Bot size={19}/></Button>
  <Button variant="destructive" className="stop" onClick={()=>stop()}><Square size={13}/>STOP {target.toUpperCase()}</Button>
  <Button variant="outline" onClick={()=>stop(true)}>Stop all</Button>
 </div></header>;
}

function Page(props:any) {
 const {page,session,tasks,overview,control,actions,setSession}=props;
 if(page==='Robots')return <RobotViews {...props} onView={props.setView}/>;
 if(['Recordings','Jobs'].includes(page))return <Records kind={page} overview={overview}/>;
 if(page==='Settings')return <SettingsView session={session}/>;
 if(!session||props.projectHome)return <Projects {...props}/>;
 return <><Button variant="ghost" size="sm" className="back" onClick={()=>{control.clear();setSession(null);}}><ChevronLeft size={14}/>Task queue</Button>
  <Workspace key={session.session_id} session={session} task={props.task||tasks.find(session.task_id)} overview={overview} control={control} busy={actions.busy} onAction={actions.act} onSelectTask={(task_id:string)=>props.select({task_id})}/></>;
}

function Notice({message,dismiss}:any) {
 return message?<div role="alert" className="notice error">{message}<button onClick={dismiss} aria-label="Dismiss message">×</button></div>:null;
}

function Footer() {
 return <footer className="app-footer"><ShieldCheck size={13}/>Native controllers own motion and recording.<BuildStatus/><span>homebrain.lab.v1</span></footer>;
}
