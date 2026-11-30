import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';

export function SimulationInput({sim,robot}:any) {
  const [joint,setJoint]=useState(0),keys=useRef(new Set<string>()),live=useRef<any>(null);
  live.current={sim,robot,joint};
  useEffect(()=>installInput(live,keys,setJoint),[robot]);
  useEffect(()=>{keys.current.clear();sim.holding.current=false;sim.target.current=null;},[sim.state?.input_epoch,sim.owned]);
  const channels=sim.state?.control_schema?.channels||[],layout=controlLayout(sim.state,robot),arm=layout.arm_channels.length>0,base=layout.base_channels.length>0;
  if(!sim.owned||sim.busy||!channels.length||sim.state?.requested_profile)return null;
  const press=(key:string)=>keys.current.add(key),release=()=>{keys.current.clear();sim.neutral();};
  const buttons=[...(base?[['KeyW','Forward'],['KeyS','Backward'],['KeyA','Turn left'],['KeyD','Turn right'],...(robot==='rosmaster'?[['KeyQ','Strafe left'],['KeyE','Strafe right']]:[])]:[]),
    ...(arm?[['Minus','−'],['Equal','+'],['BracketLeft','Close gripper'],['BracketRight','Open gripper']]:[])];
  return <div className="simulation-input"><h3>Robot control · {robot.toUpperCase()}{arm&&base?' mobile base + arm':arm&&robot==='rosmaster'?' arm':''}</h3>
    {arm&&<label>Selected joint<select aria-label="Simulation selected joint" value={joint} onChange={event=>{release();setJoint(Number(event.target.value));event.currentTarget.blur();}}>
      {layout.arm_channels.map((channel:number,index:number)=><option key={channel} value={index}>{index+1} · {channels[channel].replaceAll('_',' ')}</option>)}
    </select></label>}
    {base&&<p>W/S forward/back · A/D turn{robot==='rosmaster'?' · Q/E strafe':' · no sideways motion'}</p>}
    {arm&&<p>Keys 1–6 select an arm joint; − / + move it. [ closes and ] opens the gripper.</p>}
    <p>Escape releases control. Releasing a key or touch control clears held robot input.</p>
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
  const up=(event:KeyboardEvent)=>{if(keys.current.has(event.code))release();};
  const focus=()=>{if(blocked()&&keys.current.size)release();};
  const observer=new MutationObserver(focus);observer.observe(document.body,{childList:true,subtree:true});
  const timer=setInterval(()=>{
    const value=live.current;if(!keys.current.size)return;
    if(!value.sim.owned||value.sim.busy||blocked()||document.hidden){release();return;}
    const target=targetFor(value,keys.current);
    if(target){value.sim.target.current=target;value.sim.inputChannels.current=activeChannelsFor(value,keys.current);value.sim.holding.current=true;}
  },100);
  document.addEventListener('focusin',focus);document.addEventListener('keydown',down);document.addEventListener('keyup',up);window.addEventListener('blur',release);
  return ()=>{clearInterval(timer);observer.disconnect();document.removeEventListener('focusin',focus);document.removeEventListener('keydown',down);document.removeEventListener('keyup',up);window.removeEventListener('blur',release);release();};
}

function targetFor({sim,robot,joint}:any,keys:Set<string>) {
  const state=sim.state,limits=state?.limits,channels=state?.control_schema?.channels;
  if(!limits||!channels||state.requested_profile)return null;
  const layout=controlLayout(state,robot),arm=layout.arm_channels,base=layout.base_channels;
  const sign=(positive:string,negative:string)=>Number(keys.has(positive))-Number(keys.has(negative));
  const target=[...(sim.target.current||state.target||state.observation)];
  if(arm.length){
    const channel=arm[Math.min(joint,arm.length-1)];
    target[channel]+=sign('Equal','Minus')*(channel===layout.gripper_channel?1:.2);
    target[layout.gripper_channel]+=sign('BracketRight','BracketLeft')*layout.gripper_open_sign;
    for(const index of arm)target[index]=Math.max(state.observation[index]-2,Math.min(state.observation[index]+2,target[index]));
  }
  const velocities=robot==='tank'?[.1*sign('KeyW','KeyS'),.2*sign('KeyA','KeyD')]
    :[.1*sign('KeyW','KeyS'),.1*sign('KeyQ','KeyE'),.2*sign('KeyA','KeyD')];
  base.forEach((channel:number,index:number)=>{target[channel]=velocities[index];});
  return target.map((value:number,index:number)=>Math.max(limits[0][index],Math.min(limits[1][index],value)));
}

function controlLayout(state:any,robot:string) {
  if(state?.control_schema?.layout)return state.control_schema.layout;
  const count=state?.control_schema?.channels?.length||0;
  return count===6?{arm_channels:[0,1,2,3,4,5],base_channels:[],gripper_channel:5,gripper_open_sign:robot==='rosmaster'?-1:1}
    :{arm_channels:[],base_channels:count===2||count===3?Array.from({length:count},(_,index)=>index):[]};
}

function activeChannelsFor({sim,robot,joint}:any,keys:Set<string>) {
  const layout=controlLayout(sim.state,robot),result=new Set<number>();
  const pressed=(values:string[])=>values.some(key=>keys.has(key));
  if(layout.arm_channels.length&&pressed(['Equal','Minus']))result.add(layout.arm_channels[Math.min(joint,layout.arm_channels.length-1)]);
  if(layout.arm_channels.length&&pressed(['BracketLeft','BracketRight']))result.add(layout.gripper_channel);
  if(layout.base_channels.length&&pressed(['KeyW','KeyS']))result.add(layout.base_channels[0]);
  if(layout.base_channels.length&&pressed(['KeyA','KeyD']))result.add(layout.base_channels[robot==='tank'?1:2]);
  if(layout.base_channels.length===3&&pressed(['KeyQ','KeyE']))result.add(layout.base_channels[1]);
  return [...result].sort((a,b)=>a-b);
}
