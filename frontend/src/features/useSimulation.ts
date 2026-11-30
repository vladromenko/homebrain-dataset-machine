import { useEffect, useMemo, useState } from 'react';
import { api, lab } from '@/lib/api';

export function useSimulation(robot: string, kind: string) {
  const [state, setState] = useState<any>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const control = useMemo(() => new SimulationControl(robot, kind), [robot, kind]);
  useEffect(() => {setState(null); setError(''); return control.install(setState, setError, setBusy);}, [control]);
  return {state, error, busy, command: control.command.bind(control), owned: control.owned,
    holding: control.holding, target: control.target, inputChannels:control.inputChannels, setTarget: control.setTarget.bind(control), neutral: control.neutral.bind(control),
    viewPreparing:control.starting||state?.view_preparation_owner===control.owner};
}

class SimulationControl {
  owner = `homebrain-sim-${crypto.randomUUID()}`; owned = false; active = false; closed = true;
  target: {current:number[]|null} = {current:null}; holding = {current:false}; state:any = null; sequence = 0; inputGeneration = 0;
  inputChannels:{current:number[]|null}={current:null};
  interactionMode='playground_v1';
  starting=false;startRequest=0;
  show = (_value:any) => {}; fail = (_value:string) => {}; busy = (_value:boolean) => {};
  constructor(public robot:string, public kind:string) {
    try {const saved=localStorage.getItem('homebrain.simulation.mode.v1.'+robot);
      if(saved==='playground_v1'||saved==='bounded_task_v1')this.interactionMode=saved;
    }catch{}
  }
  call(command:string, values:any = {}) {
    return api(`${lab}/simulation/${this.kind}`, {command, arguments:{operator:this.owner, ...values}});
  }
  accept(value:any) {
    if (!this.active || this.closed) return;
    if (value.snapshot_monotonic_ns && this.state?.snapshot_monotonic_ns > value.snapshot_monotonic_ns) return;
    if (this.state?.input_epoch && value.input_epoch !== this.state.input_epoch) this.clear();
    if(value.interaction_mode)this.interactionMode=value.interaction_mode;
    this.state=value; this.show(value);
    if (this.owned && value.owner !== this.owner) {this.owned=false;this.clear();}
  }
  clear() {this.inputGeneration++; this.holding.current=false; this.target.current=null;this.inputChannels.current=null;}
  setTarget(index:number, value:number, initial:number[]) {
    const values=[...(this.target.current || initial)]; values[index]=value; this.target.current=values;
  }
  async command(name:string, values:any = {}) {
    const requestAtEntry=this.startRequest;
    this.busy(true); this.fail('');
    if (['scene','select','reset','restore','close','start','pause','mode'].includes(name)) this.clear();
    if(['pause','close'].includes(name)){this.startRequest++;this.starting=false;}
    if(name==='pause')this.owned=false;
    if(name==='close'){this.closed=true;this.owned=false;this.show({...this.state,viewer_closing:true});}
    try {
      let value;
      if (name==='start') value=await this.start();
      else if (name==='scene') value=await this.prepareScene(values);
      else if (name==='pause') {value=await this.call('release'); this.owned=false;}
      else value=await this.call(name,{seed:0,...values});
      if(name==='mode')try{localStorage.setItem('homebrain.simulation.mode.v1.'+this.robot,value.interaction_mode);}catch{}
      if (name==='close') {this.closed=true; this.owned=false; this.state=null; this.show(null);}
      else this.accept(value);
      return true;
    } catch (failure) {if(this.active){
      if(name==='start')this.stop();
      if(name==='close')this.show({...this.state,viewer_closed:true});
      this.fail(simulationFailure(failure));
    }return false;}
    finally {if(name==='start'&&this.startRequest===requestAtEntry+1)this.starting=false;if(this.active) this.busy(false);}
  }
  async start() {
    const request=++this.startRequest,interactionMode=this.interactionMode;this.starting=true;this.closed=true;
    const opened=await this.call('start');if(request!==this.startRequest||!this.active)throw Error('Simulation start cancelled');
    const profile=this.robot==='so101'?'so101_pick_place_sim':this.robot==='rosmaster'?'rosmaster_mobile_arm_v1_sim':`${this.robot}_dock_sim`;
    const passive=!this.isViewerReady(opened.world_id)||(this.kind==='individual'&&opened.profile!==profile);
    const view=`${this.owner}:${request}`;
    await this.call('claim',{expected_input_epoch:opened.input_epoch,
      ...(opened.view_preparation_owner===this.owner?{expected_view_id:opened.view_preparation_id}:{})});this.clear();this.owned=true;
    await this.call('neutral');
    const agent=this.state?.world_id===opened.world_id&&this.state?.selected?this.state.selected:this.robot;
    const values={interaction_mode:interactionMode,...(this.kind==='individual'?{profile}:{agent}),
      ...(passive?{view_only:true,view_preparation_id:view}:{})};
    const prepared=await this.call(this.kind==='individual'?'profile':'select',values);
    if(request!==this.startRequest||!this.active)throw Error('Simulation start cancelled');
    this.closed=false;this.accept(prepared);
    const world=await this.viewerReady(request);
    if(request!==this.startRequest)throw Error('Simulation start cancelled');
    const snapshot=await api(`${lab}/simulation/${this.kind}`);
    if(request!==this.startRequest||snapshot.world_id!==world)throw Error('Simulation world changed while loading; select Take robot control again');
    if(passive&&snapshot.view_preparation_id!==view)throw Error('Simulation view preparation was stopped; select Take robot control again');
    if(!passive&&snapshot.owner!==this.owner&&(snapshot.owner!==null||snapshot.stop_reason!=='operator_heartbeat_expired'))
      throw Error('Simulation was stopped or changed owner; select Take robot control again');
    if(document.hidden||!document.hasFocus())throw Error('Return to the simulation and select Take robot control');
    const value=await this.call('claim',{expected_input_epoch:snapshot.input_epoch,...(passive?{expected_view_id:view}:{})});
    if(request!==this.startRequest||!this.active||this.closed||document.hidden||!document.hasFocus()){
      await this.call('release').catch(()=>{});throw Error('Simulation start cancelled');
    }
    this.clear();this.owned=true;this.fail('');return value;
  }
  async prepareScene(values:any) {
    const request=++this.startRequest;
    await this.neutral();
    if(request!==this.startRequest||!this.active||this.closed||!this.owned)throw Error('Scene preparation cancelled; select Take robot control again');
    const snapshot=await api(`${lab}/simulation/${this.kind}`);
    this.accept(snapshot);
    if(request!==this.startRequest||!this.active||this.closed||!this.owned||snapshot.owner!==this.owner)
      throw Error('Scene preparation cancelled; select Take robot control again');
    this.owned=false;this.starting=true;
    try {
      const value=await this.call('scene',{seed:0,...values,expected_input_epoch:snapshot.input_epoch,
        view_only:true,view_preparation_id:`${this.owner}:scene:${request}`});
      if(request!==this.startRequest||!this.active||this.closed)throw Error('Scene preparation cancelled');
      return value;
    } finally {if(request===this.startRequest)this.starting=false;}
  }
  isViewerReady(world:string) {
    const frame=document.querySelector<HTMLIFrameElement>('iframe[title="Native MuJoCo interactive 3D viewer"]');
    return frame?.dataset.worldId===(world||'')&&!!(frame.contentWindow as any)?.__homebrainNativeViewer?.readySent;
  }
  async viewerReady(request:number) {
    const end=Date.now()+180000;
    while(this.active&&!this.closed&&request===this.startRequest&&Date.now()<end){
      if(!this.state?.requested_profile&&!this.state?.requested_scene&&this.isViewerReady(this.state?.world_id))return this.state?.world_id;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    throw Error('Native simulation view did not become ready; held inputs remain cleared');
  }
  async neutral() {
    this.clear();
    if (!this.owned||this.starting) return;
    const generation=this.inputGeneration;
    try {this.accept(await this.call('neutral'));}
    catch (failure) {if(this.owned&&generation===this.inputGeneration){this.stop();if(this.active)this.fail(simulationFailure(failure));}}
  }
  stop() {
    const release=this.owned||this.starting||this.state?.view_preparation_owner===this.owner;
    this.startRequest++;this.starting=false;this.clear();
    if(release) {this.owned=false; this.call('release').catch(()=>{});}
  }
  async poll() {
    if(this.closed) return;
    const generation=this.inputGeneration;
    if(!this.owned){
      try{const value=await api(`${lab}/simulation/${this.kind}`);if(generation===this.inputGeneration)this.accept(value);}
      catch(failure){if(generation===this.inputGeneration)throw failure;}return;
    }
    const input=this.holding.current && this.target.current;
    try {
      // Native ownership can expire while the browser initializes a replacement 3D world.
      if(!await this.refreshInput(generation,!!input))return;
      const values=input?{target:this.freshTarget(),input_epoch:this.state?.input_epoch,
        sequence:++this.sequence,snapshot_monotonic_ns:this.state?.snapshot_monotonic_ns,
        ...(this.inputChannels.current?{active_channels:this.inputChannels.current}:{})}:{};
      const value=await this.call(input?'input':'heartbeat',values);
      if(generation===this.inputGeneration)this.accept(value);
    } catch(failure) {
      if(generation===this.inputGeneration&&!await this.recoverInputExpiry(failure,generation))throw failure;
    }
  }
  async recoverInputExpiry(failure:unknown,generation:number) {
    if(!String(failure).includes('Obsolete input ownership'))return false;
    const value=await api(`${lab}/simulation/${this.kind}`);
    if(generation!==this.inputGeneration)return true;
    if(value.owner!==this.owner||value.input_epoch===this.state?.input_epoch||value.input_receipt?.reason!=='input_expired')return false;
    this.accept(value);
    this.fail('Held simulation input expired and was cleared. Press the control again.');
    return true;
  }
  async refreshInput(generation:number,requireHeld=true) {
    const value=await api(`${lab}/simulation/${this.kind}`);
    if(generation!==this.inputGeneration)return false;
    this.accept(value);
    return generation===this.inputGeneration&&this.owned&&(!requireHeld||(this.holding.current&&!!this.target.current));
  }
  freshTarget() {
    const target=this.target.current||[],state=this.state;
    const arm=state?.control_schema?.layout?.arm_channels||(target.length===6?[0,1,2,3,4,5]:[]);
    return target.map((value,index)=>{
      const measured=state?.observation?.[index];
      const bounded=arm.includes(index)&&typeof measured==='number'?Math.max(measured-2,Math.min(measured+2,value)):value;
      return state?.limits?Math.max(state.limits[0][index],Math.min(state.limits[1][index],bounded)):bounded;
    });
  }
  install(show:any, fail:any, busy:any) {
    this.show=show; this.fail=fail; this.busy=busy; this.active=true;
    return installSimulation(this);
  }
}

function installSimulation(control:SimulationControl) {
  let inFlight=false;
  const timer=setInterval(async()=>{
    if(document.hidden || !document.hasFocus() || inFlight) return;
    inFlight=true;
    try {await control.poll();}
    catch(failure) {
      if(control.starting&&String(failure).includes('Управление остановлено')){control.owned=false;control.clear();}
      else if(control.active&&control.owned){control.stop();control.fail(simulationFailure(failure));}
    }
    finally {inFlight=false;}
  }, 400);
  const stop=()=>control.stop(),removeFocus=installSimulationFocus(control);
  window.addEventListener('homebrain-stop-simulation',stop);
  return ()=>{
    control.active=false; clearInterval(timer); removeFocus(); stop();
    window.removeEventListener('homebrain-stop-simulation',stop);
  };
}

function installSimulationFocus(control:SimulationControl) {
  let blocked=false,blurTimer:ReturnType<typeof setTimeout>|undefined;
  const focus=()=>{
    const next=!!(document.activeElement?.closest('input,select,textarea,[contenteditable=true],.assistant-slot')||document.querySelector('[role=dialog]'));
    if(next&&!blocked)void control.neutral();blocked=next;
  };
  const blur=()=>{
    control.clear();clearTimeout(blurTimer);
    blurTimer=setTimeout(()=>{if(document.hidden||!document.hasFocus())control.stop();else void control.neutral();},0);
  };
  const visibility=()=>{if(document.hidden)control.stop();};
  const observer=new MutationObserver(focus);observer.observe(document.body,{childList:true,subtree:true});
  document.addEventListener('focusin',focus);window.addEventListener('blur',blur);document.addEventListener('visibilitychange',visibility);
  return ()=>{
    clearTimeout(blurTimer);observer.disconnect();document.removeEventListener('focusin',focus);
    window.removeEventListener('blur',blur);document.removeEventListener('visibilitychange',visibility);
  };
}

function simulationFailure(failure:unknown) {
  const message=String(failure);
  if(message.includes('Управление остановлено')||message.includes('Obsolete input ownership'))
    return 'Simulation control was released. Select Take robot control before sending another input.';
  if(message.includes('Сценой управляет другая страница'))
    return 'Another page owns this simulation. Release control on that page before claiming it here.';
  return message;
}
