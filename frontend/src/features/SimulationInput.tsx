import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';

export function SimulationInput({sim,robot}:any) {
  const [joint,setJoint]=useState(0),keys=useRef(new Set<string>()),live=useRef<any>(null);
  live.current={sim,robot,joint};
  useEffect(()=>installInput(live,keys,setJoint),[robot]);
  useEffect(()=>{keys.current.clear();sim.holding.current=false;sim.target.current=null;},[sim.state?.input_epoch,sim.owned]);
  const channels=sim.state?.control_schema?.channels||[],arm=channels.length===6;
  if(!sim.owned||sim.busy||!channels.length||sim.state?.requested_profile)return null;
  const press=(key:string)=>keys.current.add(key),release=()=>{keys.current.clear();sim.neutral();};
  const buttons=arm?[['Minus','−'],['Equal','+'],['BracketLeft','Close gripper'],['BracketRight','Open gripper']]
    :[['KeyW','Forward'],['KeyS','Backward'],['KeyA','Turn left'],['KeyD','Turn right'],...(robot==='rosmaster'?[['KeyQ','Strafe left'],['KeyE','Strafe right']]:[])];
  return <div className="simulation-input"><h3>Robot control · {robot.toUpperCase()}{arm&&robot==='rosmaster'?' arm':''}</h3>
    {arm&&<label>Selected joint<select aria-label="Simulation selected joint" value={joint} onChange={event=>{release();setJoint(Number(event.target.value));event.currentTarget.blur();}}>
      {channels.map((name:string,index:number)=><option key={name} value={index}>{index+1} · {name.replaceAll('_',' ')}</option>)}
    </select></label>}
    <p>{arm?'Keys 1–6 select a joint; − / + move it. [ closes and ] opens the gripper.':'W/S forward/back · A/D turn'+(robot==='rosmaster'?' · Q/E strafe':' · no sideways motion')} · Escape releases control.</p>
    <div className="robot-tabs">{buttons.map(([key,label])=><Button key={key} variant="outline" style={{minHeight:44,touchAction:'none'}}
      aria-label={`Simulation ${label}`} onPointerDown={event=>{event.preventDefault();event.currentTarget.focus();event.currentTarget.setPointerCapture(event.pointerId);press(key);}}
      onPointerUp={release} onPointerCancel={release} onLostPointerCapture={release}>{label}</Button>)}</div>
    <p>Release holds an arm at its measured position or commands zero base velocity. Robot cameras keep their fixed calibration.</p>
  </div>;
}

function installInput(live:any,keys:any,setJoint:any) {
  const release=()=>{keys.current.clear();live.current.sim.neutral();};
  const blocked=()=>document.activeElement?.closest('input,select,textarea,[contenteditable=true],.assistant-slot')||document.querySelector('[role=dialog]');
  const down=(event:KeyboardEvent)=>{
    const value=live.current;if(!value.sim.owned||value.sim.busy||blocked()||event.repeat||event.metaKey||event.ctrlKey||event.altKey)return;
    if(event.code==='Escape'){event.preventDefault();keys.current.clear();value.sim.command('pause');}
    else if(/^Digit[1-6]$/.test(event.code)){event.preventDefault();release();setJoint(Number(event.code.slice(-1))-1);}
    else if(['Minus','Equal','BracketLeft','BracketRight','KeyW','KeyS','KeyA','KeyD','KeyQ','KeyE'].includes(event.code)) {
      event.preventDefault();keys.current.add(event.code);
    }
  };
  const up=(event:KeyboardEvent)=>{if(keys.current.has(event.code)){keys.current.delete(event.code);if(!keys.current.size)release();}};
  const focus=()=>{if(blocked()&&keys.current.size)release();};
  const observer=new MutationObserver(focus);observer.observe(document.body,{childList:true,subtree:true});
  const timer=setInterval(()=>{
    const value=live.current;if(!keys.current.size)return;
    if(!value.sim.owned||value.sim.busy||blocked()||document.hidden){release();return;}
    const target=targetFor(value,keys.current);
    if(target){value.sim.target.current=target;value.sim.holding.current=true;}
  },100);
  document.addEventListener('focusin',focus);document.addEventListener('keydown',down);document.addEventListener('keyup',up);window.addEventListener('blur',release);
  return ()=>{clearInterval(timer);observer.disconnect();document.removeEventListener('focusin',focus);document.removeEventListener('keydown',down);document.removeEventListener('keyup',up);window.removeEventListener('blur',release);release();};
}

function targetFor({sim,robot,joint}:any,keys:Set<string>) {
  const state=sim.state,limits=state?.limits,channels=state?.control_schema?.channels;
  if(!limits||!channels||state.requested_profile)return null;
  const sign=(positive:string,negative:string)=>Number(keys.has(positive))-Number(keys.has(negative));
  let target;
  if(channels.length===6){
    target=[...(sim.target.current||state.observation)];
    target[joint]+=sign('Equal','Minus')*(joint===5?1:.2);
    target[5]+=sign('BracketRight','BracketLeft');
    target=target.map((value:number,index:number)=>Math.max(state.observation[index]-2,Math.min(state.observation[index]+2,value)));
  } else target=robot==='tank'?[.1*sign('KeyW','KeyS'),.2*sign('KeyA','KeyD')]
    :[.1*sign('KeyW','KeyS'),.1*sign('KeyQ','KeyE'),.2*sign('KeyA','KeyD')];
  return target.map((value:number,index:number)=>Math.max(limits[0][index],Math.min(limits[1][index],value)));
}
