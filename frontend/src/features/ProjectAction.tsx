import {useEffect,useRef,useState} from 'react';
import {Button} from '@/components/ui/button';
import {Card} from '@/components/ui/card';
import {available,blocked,actionName,argumentsFor,rawLeaderCollection} from './projectActions';
import {ProtocolFields} from './ProjectProtocol';

export function ProjectAction({session,busy,onAction,inputMode,onSelectTask}:any) {
 const operator=session.project_state.operator;
 const actions=available(session);
 const [chosen,setChosen]=useState('');
 const [values,setValues]=useState<Record<string,any>>({});
 const preferred=operator?.recommended_action?.action;
 const action=actions.includes(chosen)?chosen:actions.includes(preferred)?preferred:actions[0];
 const captures=session.project_state.homebrain_operations||[];
 const sha=captures.find((row:any)=>row.native_acknowledgement?.views)?.native_acknowledgement.sha256;
 const phase=operator?.required_phase||session.project_state.required_phase||(session.state==='relocation'?'relocation_closed':'placement_closed');
 const reason=blocked(session,action,values,busy,inputMode);
 const qualification=session.project_state.input_mode_qualification?.[inputMode||session.project_state.input_mode||'leader'];
 useEffect(()=>{setChosen('');setValues({});},[session.session_id,session.state,preferred]);
 useAutomaticReadback(session,busy,onAction);
 const set=(name:string,value:any)=>setValues(old=>({...old,[name]:value}));
 return <Card className="project-actions"><div className="list-heading"><h3>Next step</h3>
  </div><details><summary>Other available project steps</summary><select aria-label="Available project step" value={action||''} onChange={event=>setChosen(event.target.value)}>
   {actions.map((name:string)=><option key={name} value={name}>{actionName(session,name)}</option>)}</select></details>
  <ProtocolFields {...{action,values,set,phase,session,sha,inputMode}}/>
  {action===preferred&&operator?.recommended_action?.prerequisites?.length>0&&<p>{operator.recommended_action.prerequisites.join(' · ')}</p>}
  {reason&&<p role="status">{reason}</p>}
  {rawLeaderCollection(session,inputMode)&&qualification?.current===false&&
   <p>{operator?.task_kind==='motor_demonstration'?'Native leader recording is available. Motor-development admission is reviewed separately; scientific station qualification remains separate.':'Native leader recording is available. Scientific qualification is pending; this technical pilot is ineligible for training.'}</p>}
  {action==='start'&&session.project_state.operator?.task_kind==='component_pilot'&&qualification?.current===false&&onSelectTask&&
   <Button variant="outline" disabled={busy} onClick={()=>onSelectTask('station-setup')}>Open station check</Button>}
  <Button disabled={!!reason} onClick={()=>onAction(action,argumentsFor(action,values,phase,sha,session,inputMode))}>
   {actionName(session,action)||'Awaiting project readback'}</Button>
 </Card>;
}

function useAutomaticReadback(session:any,busy:boolean,onAction:any) {
 const attempted=useRef(new Set<string>());
 useEffect(()=>{
  if(busy||session.pending_work.length)return;
  const ready=session.permitted_actions.includes('readiness')?'readiness':null;
  const saved=session.state==='save'&&session.permitted_actions.includes('refresh')&&!session.recording.active&&session.recording.state!=='saving';
  const action=saved?'refresh':ready;
  const key=`${session.session_id}:${action}:${saved?session.recording.last_episode?.episode_id||'saved':'initial'}`;
  if(action&&!attempted.current.has(key)){attempted.current.add(key);onAction(action,{});}
 },[session,busy,onAction]);
}
