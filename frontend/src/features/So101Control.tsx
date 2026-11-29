import {useEffect,useState} from 'react';
import {Minus,Plus} from 'lucide-react';
import {Button} from '@/components/ui/button';
import {HoldButton} from './HoldButton';
import {jointKeys} from './so101Input';

export function inputModeLocked(session:any) {
 return session.project_state.input_mode_bound===true||
  ['prepared_attempt','native_recording_provenance','replacement_lineage'].includes(session.project_state.operator?.input_mode?.source);
}

export function useInputMode(session:any) {
 const [mode,setMode]=useState(session?.project_state.input_mode||'manual');
 useEffect(()=>{if(session?.project_state.input_mode)setMode(session.project_state.input_mode);},[session?.session_id,session?.project_state.input_mode]);
 return [mode,setMode] as const;
}

export function InputMode({mode,setMode,enabled,busy}:any) {
 return <label className="input-mode">SO101 input mode<select aria-label="SO101 input mode" value={mode}
  disabled={enabled||busy} onChange={event=>setMode(event.target.value)}>
  <option value="manual">Touch / keyboard · follower only</option><option value="leader">Physical leader</option>
 </select><small>{enabled?'The active or prepared attempt retains its input mode.':'Changing mode requires an explicit Start control.'}</small></label>;
}

export function So101Control({control,session,enabled=false,mode}:any) {
 const manual=control.native?.manual||session?.readiness.manual;
 const selected=mode||session?.project_state.input_mode||'manual';
 const [precision,setPrecision]=useState(true);
 useEffect(()=>{control.setPrecision(precision);},[precision]);
 if(selected==='leader')return <div className="leader-instruction"><strong>Physical leader mode</strong>
  <p>After Start control, the calibrated follower tracks the physical leader. Direct joint buttons are inactive.</p></div>;
 return <section aria-label="SO101 manual joint control" className="so101-jog">
  <p>Hold a joint direction or gripper button. Release to stop. Studio applies calibrated step and speed limits.</p>
  <Button variant="outline" aria-pressed={precision} onClick={()=>setPrecision(value=>!value)}>
   {precision?'Precision speed':'Normal speed'}</Button>
  {manual?.joints?.length?<div className="joint-controls">{manual.joints.map((joint:any,index:number)=><JointJog
   key={joint.name} {...{joint,index,control}} enabled={enabled&&control.connected}/>)}</div>:
   <p role="status">Native joint capabilities are unavailable. No joint movement is available until Studio reports them.</p>}
  <p className="muted">No leader is needed in this mode. Native measured state, calibration and watchdog remain authoritative.</p>
  <p className="muted">Gamepad: left stick first two joints, right stick elbow/wrist flex, shoulders wrist roll, triggers gripper. Return to neutral after focus loss; B stops.</p>
 </section>;
}

function JointJog({joint,index,control,enabled}:any) {
 const keys=jointKeys[index]?.map(code=>code.replace('Key','')).join(' / ');
 return <div className="joint-row"><div><strong>{joint.label||joint.name}</strong>
  <small>{joint.min}–{joint.max} {joint.unit?.replaceAll('_',' ')}{keys?` · keys ${keys}`:''}</small></div>
  <HoldButton label={`${joint.label||joint.name} decrease`} enabled={enabled} onHold={(held:boolean)=>control.manualKey(joint.name,-1,held)}><Minus/></HoldButton>
  <HoldButton label={`${joint.label||joint.name} increase`} enabled={enabled} onHold={(held:boolean)=>control.manualKey(joint.name,1,held)}><Plus/></HoldButton>
 </div>;
}
