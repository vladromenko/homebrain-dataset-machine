import {typing,standardPad,neutralPad} from './controlMappings';

export const jointKeys=[['KeyQ','KeyA'],['KeyW','KeyS'],['KeyE','KeyD'],['KeyR','KeyF'],['KeyT','KeyG'],['KeyY','KeyH']];
const available=()=>!document.hidden&&document.hasFocus()&&!typing()&&!document.querySelector('[role="dialog"]');

export function installSo101Input(ws:WebSocket,precision:React.RefObject<boolean>,current:()=>any) {
 const held=new Map<string,{joint:string;direction:number}>();let sequence=0;const pad={blocked:true};
 const send=(neutral=false)=>{
  const {session,manual,proof}=current();
  if(!manualAllowed(session,proof))return;
  const velocities:Record<string,number>={};
  for(const value of held.values())velocities[value.joint]=Math.max(-1,Math.min(1,(velocities[value.joint]||0)+value.direction));
  if(ws.readyState===WebSocket.OPEN&&ws.bufferedAmount<65536)ws.send(JSON.stringify({kind:'manual_input',
   velocities:neutral?{}:velocities,precision:precision.current,sequence:++sequence,
   expected_native_generation:session.readiness.native_stop_generation,expected_input_epoch:proof.epoch,input_window:proof.window}));
  if(!manual?.joints?.length)held.clear();
 };
 const clear=()=>{if(held.size)send(true);held.clear();pad.blocked=true;};
 const screen=(event:Event)=>{
  const {joint,direction,pressed,source}=(event as CustomEvent).detail;
  if(!pressed&&!held.has(source))return;
  if(pressed&&available())held.set(source,{joint,direction});else held.delete(source);
  send();
 };
 const key=(event:KeyboardEvent,pressed:boolean)=>manualKey(event,pressed,current,held,send);
 const down=(event:KeyboardEvent)=>key(event,true),up=(event:KeyboardEvent)=>key(event,false);
 const tick=setInterval(()=>{if(!available())clear();else {const changed=manualPad(held,current().manual,pad);if(held.size||changed)send();}},80);
 const events=['homebrain-release','homebrain-clear-inputs'];events.forEach(name=>ws.addEventListener(name,clear));
 ws.addEventListener('homebrain-manual-input',screen);window.addEventListener('keydown',down);window.addEventListener('keyup',up);
 window.addEventListener('blur',clear);window.addEventListener('homebrain-clear-control-inputs',clear);
 window.addEventListener('gamepaddisconnected',clear);
 const hidden=()=>{if(document.hidden)clear();};document.addEventListener('visibilitychange',hidden);
 return()=>{clear();clearInterval(tick);events.forEach(name=>ws.removeEventListener(name,clear));
  ws.removeEventListener('homebrain-manual-input',screen);window.removeEventListener('keydown',down);window.removeEventListener('keyup',up);
  window.removeEventListener('blur',clear);window.removeEventListener('homebrain-clear-control-inputs',clear);document.removeEventListener('visibilitychange',hidden);window.removeEventListener('gamepaddisconnected',clear);};
}

function manualAllowed(session:any,proof:any) {
 if(!session||session.project_state.input_mode==='leader'||!proof.epoch)return false;
 const authority=session.project_state.operator?.phase_authority;
 if(authority)return authority.control_target==='so101'&&session.readiness.native_control_active===true&&session.readiness.native_control_owned===true;
 return ['enabled','starting','recording'].includes(session.state);
}

function manualPad(held:Map<string,{joint:string;direction:number}>,manual:any,state:{blocked:boolean}) {
 const previous=[...held.keys()].filter(key=>key.startsWith('gamepad:'));previous.forEach(key=>held.delete(key));
 const pad=standardPad();if(!pad)return previous.length>0;
 if(neutralPad(pad))state.blocked=false;
 if(pad.buttons[1]?.pressed)state.blocked=true;
 if(state.blocked)return previous.length>0;
 const axis=(index:number)=>Math.abs(pad.axes[index]||0)<.12?0:pad.axes[index];
 const button=(index:number)=>pad.buttons[index]?.value||0;
 const values=[axis(0),-axis(1),-axis(3),axis(2),button(4)-button(5),button(7)-button(6)];
 values.forEach((direction,index)=>{const joint=manual?.joints?.[index];if(direction&&joint)held.set('gamepad:'+index,{joint:joint.name,direction});});
 return previous.length>0;
}

function manualKey(event:KeyboardEvent,pressed:boolean,current:()=>any,held:Map<string,{joint:string;direction:number}>,send:()=>void) {
 const {session,manual}=current();
 if(session?.project_state.input_mode==='leader')return;
 const index=jointKeys.findIndex(pair=>pair.includes(event.code));
 const joint=manual?.joints?.[index];if(!joint)return;
 if(pressed&&(!available()||event.repeat||event.ctrlKey||event.altKey||event.metaKey))return;
 event.preventDefault();const source='keyboard:'+event.code;
 if(!pressed&&!held.has(source))return;
 if(pressed)held.set(source,{joint:joint.name,direction:jointKeys[index][0]===event.code?1:-1});else held.delete(source);
 send();
}
