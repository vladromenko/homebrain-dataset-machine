import { useEffect, useMemo, useState } from 'react';
import { api, lab } from '@/lib/api';

export function useSimulation(robot: string, kind: string) {
  const [state, setState] = useState<any>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const control = useMemo(() => new SimulationControl(robot, kind), [robot, kind]);
  useEffect(() => {setState(null); setError(''); return control.install(setState, setError, setBusy);}, [control]);
  return {state, error, busy, command: control.command.bind(control), owned: control.owned,
    holding: control.holding, target: control.target, setTarget: control.setTarget.bind(control), neutral: control.neutral.bind(control)};
}

class SimulationControl {
  owner = `homebrain-sim-${crypto.randomUUID()}`; owned = false; active = false; closed = true;
  target: {current:number[]|null} = {current:null}; holding = {current:false}; state:any = null; sequence = 0; inputGeneration = 0;
  interactionMode='playground_v1';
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
    if (this.owned && value.owner !== this.owner) {this.owned=false; this.clear();}
  }
  clear() {this.inputGeneration++; this.holding.current=false; this.target.current=null;}
  setTarget(index:number, value:number, initial:number[]) {
    const values=[...(this.target.current || initial)]; values[index]=value; this.target.current=values;
  }
  async command(name:string, values:any = {}) {
    this.busy(true); this.fail('');
    const interactionMode=this.interactionMode;
    if (['scene','select','reset','restore','close','start','pause','mode'].includes(name)) this.clear();
    if(name==='pause')this.owned=false;
    if(name==='close'){this.closed=true;this.owned=false;this.show({...this.state,viewer_closing:true});}
    try {
      let value;
      if (name==='start') {
        await this.call('start'); this.closed=false; await this.call('claim'); this.owned=true;
        value=await this.call(this.kind==='individual'?'profile':'select', this.kind==='individual'
          ? {profile:this.robot==='so101'?'so101_pick_place_sim':`${this.robot}_dock_sim`,interaction_mode:interactionMode} : {agent:this.robot});
      } else if (name==='pause') {value=await this.call('release'); this.owned=false;}
      else value=await this.call(name,{seed:0,...values});
      if(name==='mode')try{localStorage.setItem('homebrain.simulation.mode.v1.'+this.robot,value.interaction_mode);}catch{}
      if (name==='close') {this.closed=true; this.owned=false; this.state=null; this.show(null);}
      else this.accept(value);
    } catch (failure) {if(this.active){
      if(name==='close')this.show({...this.state,viewer_closed:true});
      this.fail(simulationFailure(failure));
    }}
    finally {if(this.active) this.busy(false);}
  }
  async neutral() {
    this.clear();
    if (!this.owned) return;
    const generation=this.inputGeneration;
    try {this.accept(await this.call(this.kind==='individual'?'neutral':'pause'));}
    catch (failure) {if(this.owned&&generation===this.inputGeneration){this.stop();if(this.active)this.fail(simulationFailure(failure));}}
  }
  stop() {
    this.clear();
    if(this.owned) {this.owned=false; this.call('release').catch(()=>{});}
  }
  async poll() {
    if(this.closed) return;
    if(!this.owned) return this.accept(await api(`${lab}/simulation/${this.kind}`));
    const input=this.holding.current && this.target.current;
    const values=input?{target:this.target.current,input_epoch:this.state?.input_epoch,
      sequence:++this.sequence,snapshot_monotonic_ns:this.state?.snapshot_monotonic_ns}:{};
    const generation=this.inputGeneration;
    try {
      const value=await this.call(input?(this.kind==='individual'?'input':'target'):'heartbeat',values);
      if(generation===this.inputGeneration)this.accept(value);
    } catch(failure) {if(generation===this.inputGeneration)throw failure;}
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
    catch(failure) {if(control.active && control.owned) {control.stop(); control.fail(simulationFailure(failure));}}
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
