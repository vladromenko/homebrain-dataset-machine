import {sightlines} from './projectActions';

export function ProtocolFields({action,values,set,phase,session,sha,inputMode}:any) {
 if(['mark','observe_pilot'].includes(action))return <ObservationFields {...{action,values,set,phase,session}}/>;
 if(action==='confirm_attended_check')return <Check label={inputMode==='leader'?'I observed framing, native leader tracking and the physical STOP procedure in this check.':'I observed framing, follower-only manual joint/gripper movement and the physical STOP procedure in this check.'}
  checked={values.attended} set={(value:boolean)=>set('attended',value)}/>;
 if(action==='confirm_station')return <div className="protocol-fields">{sightlines.map(key=><Check key={key}
  label={key.replaceAll('_',' ')} checked={values[key]} set={(value:boolean)=>set(key,value)}/>)}
  {!sha&&<p>Capture station views first. Confirmation binds to those views.</p>}</div>;
 if(action==='reveal')return <><Field label="Evaluator observation" value={values.terminal||'unknown'}
  options={['unknown','left','right','surface','held','outside']} set={(value:string)=>set('terminal',value)}/>
  <Check label="Relation stayed fixed until evaluator reveal." checked={values.preserved} set={(value:boolean)=>set('preserved',value)}/></>;
 if(action==='close_incomplete')return <label>Reason for interruption<input aria-label="Reason for incomplete attempt" value={values.reason||''}
  maxLength={300} placeholder="What interrupted this attempt?" onChange={event=>set('reason',event.target.value)}/></label>;
 if(action==='replace_attempt'&&session.project_state.operator?.task_kind==='technical_hardware_check')return <p>Prepare a separate technical check. The interrupted attempt and its original files remain available.</p>;
 if(action==='replace_attempt'&&session.project_state.operator?.task_kind==='motor_demonstration')return <p>Keep the failed demonstration and its observed outcome. A further motor-development attempt retains this source group and split; it does not erase the failed take.</p>;
 if(action==='replace_attempt')return <p>Use a fresh attempt for technical invalidity. The original recording, source group and split are preserved. A valid failed placement is not a retry reason.</p>;
 if(action==='freeze_study')return <Check label="I reviewed the qualified study release." checked={values.freeze_reviewed} set={(value:boolean)=>set('freeze_reviewed',value)}/>;
 return null;
}

function ObservationFields({action,values,set,phase,session}:any) {
 const fields=session.project_state.operator?.observation_fields||[
  {name:'outcome',choices:['unknown','placement_succeeded','placement_failed']},
  {name:'assistance',choices:['unknown','none','human_hand_assistance','human_relocation','attended_native_motion']},
  ...(phase==='relocation_closed'?[{name:'observed_change',choices:['unknown','confirmed','different']}]:[])];
 const labels:Record<string,string>={outcome:'Placement outcome',assistance:'Assistance at this event',observed_change:'Directly observed change'};
 return <div className="protocol-fields">{action==='mark'&&<strong>Observe now: {phase.replaceAll('_',' ')}</strong>}
  {fields.map((field:any)=><div key={field.name}><Field label={labels[field.name]||field.name.replaceAll('_',' ')}
   value={values[field.name]??'unknown'} options={field.choices} set={(value:string)=>set(field.name,value)}/>
   {field.meaning&&<small>{field.meaning}</small>}</div>)}</div>;
}

function Check({label,checked,set}:any) {
 return <label><input type="checkbox" checked={!!checked} onChange={event=>set(event.target.checked)}/>{label}</label>;
}

function Field({label,value,options,set}:any) {
 return <label>{label}<select aria-label={label} value={value} onChange={event=>set(event.target.value)}>
  {options.map((option:string)=><option key={option} value={option}>{option.replaceAll('_',' ')}</option>)}</select></label>;
}
