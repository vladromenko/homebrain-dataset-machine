import { useState } from 'react';
import { Button } from '@/components/ui/button';
import {HoldButton} from './HoldButton';
import {So101Control} from './So101Control';

export function NativeControl({robot, control, enabled = false,session,mode}: any) {
  return <div className="native-control">
    <strong>{control.connected ? 'Direct native input connected' : 'Native input disconnected'}</strong>
    {robot === 'so101' ? <So101Control {...{control,enabled,session,mode}}/> :
      robot === 'tank' ? <p>WASD / arrows or a standard gamepad. Reverse arcs and configured speed limits use the native Tank controller.</p> :
      <fieldset disabled={!enabled || !control.connected}><RosmasterControl control={control}/></fieldset>}
    {robot==='rosmaster'&&<RosmasterNativeStatus control={control}/>}
    <p className="muted">Escape clears control. Return the gamepad to neutral after focus loss. Native calibration remains authoritative.</p>
    {control.released?<Button variant="outline" onClick={control.reconnect}>Reconnect controls</Button>:
      <Button variant="outline" disabled={!control.connected} onClick={control.handoff}>Release to another screen</Button>}
  </div>;
}

export function RosmasterNativeStatus({control}:any) {
 const native=control.native||{},robot=native.robot_id||native.robot;
 if(!control.connected||(robot&&robot!=='rosmaster'))return null;
 const rows=[['Native notice',native.notice],['Native guard',native.guard],
  ['Native arm jog',native.jog_blocked],['Native leader / mirror',native.mirror?.blocked]]
  .filter(([,value])=>value!=null&&value!==''&&value!==false&&(!Array.isArray(value)||value.length));
 if(!rows.length)return null;
 return <dl aria-label="ROSMASTER native status">{rows.map(([label,value])=><div key={String(label)}>
  <dt>{label}</dt><dd>{typeof value==='string'?value:JSON.stringify(value)}</dd>
 </div>)}</dl>;
}

function RosmasterControl({control}: any) {
  const [precision, setPrecision] = useState(true);
  const arm=control.rosmaster?.arm===true;
  const send = (action: string, values: any = {}) => {control.clearInputs();control.send({kind: 'native_action', action, ...values});};
  return <>
    <p>WASD + Q/E: base · IJKL/RF or arrows: arm · , . [ ]: wrist · N/M: gripper.</p>
    <p>{arm?control.rosmaster?.base?'Base and arm profile':'Arm profile · base controls disabled':control.rosmaster?.base?'Base profile · arm controls disabled':'Waiting for matching native control profile'}</p>
    <fieldset disabled={!arm}><h4>Arm · {control.native?.arm_mode||'native mode readback pending'}</h4><div className="native-controls">
      <Button variant="outline" size="sm" onClick={() => send('arm_mode', {mode: 'cartesian'})}>Cartesian arm</Button>
      <Button variant="outline" size="sm" onClick={() => send('arm_mode', {mode: 'joint'})}>Joint arm</Button>
    </div><RosmasterArm control={control}/></fieldset><h4>Leader / Mirror</h4><div className="native-controls">
      <Button variant="outline" size="sm" disabled={!arm} onClick={() => send('leader')}>Connect leader</Button>
      <Button variant="outline" size="sm" disabled={!arm} onClick={() => send('mirror_on')}>Enable mirror</Button>
      <Button variant="outline" size="sm" onClick={() => send('mirror_off')}>Stop mirror</Button>
      <Button variant="outline" size="sm" onClick={() => send('leader_off')}>Disconnect leader</Button>
    </div><h4>Base speed</h4><div className="native-controls">
      <Button variant="outline" size="sm" onClick={() => {setPrecision(!precision); control.setPrecision(!precision);}}>
        {precision ? 'Precision speed' : 'Normal speed'}</Button>
    </div>
    <details><summary>Approved native presets</summary><fieldset disabled={!arm} className="native-controls">
      <Button variant="outline" onClick={()=>send('preset',{name:'look'})}>Look preset</Button>
      <Button variant="outline" onClick={()=>send('preset',{name:'carry'})}>Carry preset</Button></fieldset></details>
    <p className="muted">Gamepad: left stick base, shoulders yaw, right stick arm, D-pad height/pitch, triggers gripper, B stops.</p>
  </>;
}

function RosmasterArm({control}:any) {
 const enabled=control.connected&&control.rosmaster?.arm===true;
 const directions=control.native?.arm_mode==='joint'?[['Shoulder lift +','KeyI','Shoulder lift −','KeyK'],
  ['Shoulder pan +','KeyL','Shoulder pan −','KeyJ'],['Elbow +','KeyR','Elbow −','KeyF']]:
  [['Arm forward','KeyI','Arm back','KeyK'],['Arm left','KeyJ','Arm right','KeyL'],['Arm up','KeyR','Arm down','KeyF']];
 const pairs=[...directions,['Wrist pitch −','Comma','Wrist pitch +','Period'],
  ['Wrist roll −','BracketLeft','Wrist roll +','BracketRight'],['Gripper open','KeyN','Gripper close','KeyM']];
 return <div className="arm-directions" aria-label="ROSMASTER arm and gripper directions">{pairs.map(pair=><div key={pair[1]}>
  <HoldButton label={pair[0]} code={pair[1]} enabled={enabled} control={control}/>
  <HoldButton label={pair[2]} code={pair[3]} enabled={enabled} control={control}/>
 </div>)}</div>;
}
