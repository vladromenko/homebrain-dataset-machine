export const names:Record<string,string>={
 capture_station:'Capture current station views',begin_attended_check:'Begin attended check',
 confirm_attended_check:'Confirm framing, tracking and STOP',readiness:'Check readiness',
 confirm_station:'Confirm witness sightlines',start:'Prepare attempt',start_recording:'Start recording',
 finish_recording:'Finish and save',stop_recording:'Stop native recording',mark:'Confirm observed event',
 start_mobile:'Start mobile evidence',grant_relocation:'Begin relocation',predict:'Seal decision inputs',
 reveal:'Confirm evaluator outcome',close_incomplete:'Retain interrupted attempt',observe_pilot:'Confirm outcome',
 review_pilot:'Validate saved attempt',review:'Review saved evidence',refresh:'Check saved recording',
 review_motor_block:'Review collected block',replace_attempt:'Prepare replacement attempt',freeze_study:'Freeze qualified study plan',reconcile:'Reconcile native state',
};

export function available(session:any) {
 return session.permitted_actions.filter((name:string)=>names[name]
  && !(name==='start_recording'&&session.recording.active)
  && !(['finish_recording','stop_recording'].includes(name)&&!session.recording.active
    && !(name==='finish_recording'&&(interruptedTechnical(session)||completedComponent(session)))));
}

export function completedComponent(session:any) {
 const recording=session.recording||{},episode=recording.last_episode||{};
 const dataset=session.native_ids?.studio_dataset_id;
 const start=(session.project_state.homebrain_operations||[]).find((operation:any)=>{
  const ack=operation.native_acknowledgement||{};
  return operation.status==='accepted'&&ack.active===true&&ack.dataset_id===dataset
   &&!!ack.session_id&&['starting','preparing','recording'].includes(ack.state);
 });
 const expected=start?.native_acknowledgement.session_id;
 return ['component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind)&&session.state==='record'
  &&recording.active===false&&recording.state==='stopped'&&Number(recording.completed_in_session)>0
  &&recording.hardware_open!==true&&!(recording.stop_errors||[]).length&&!!dataset&&!!expected
  &&recording.dataset_id===dataset&&recording.session_id===expected&&!!recording.episode_id
  &&episode.episode_id===recording.episode_id&&episode.dataset_id===dataset&&episode.session_id===expected
  &&episode.status==='complete'&&Number(episode.frames)>0;
}

export function interruptedTechnical(session:any) {
 return session.project_state.operator?.task_kind==='technical_hardware_check'&&session.state==='record'
  &&session.recording.active===false&&!!session.recording.session_id
  &&session.recording.dataset_id===session.native_ids.studio_dataset_id;
}

export function actionName(session:any,action:string) {
 return action==='finish_recording'&&interruptedTechnical(session)?'Retain interrupted attempt':names[action];
}

export function rawLeaderCollection(session:any,inputMode?:string) {
 return ['component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind)
  &&(inputMode||session.project_state.input_mode||'leader')==='leader';
}

export function blocked(session:any,action:string,values:any,busy:boolean,inputMode?:string) {
 const authority=session.project_state.operator?.phase_authority;
 if(busy||!action||session.pending_work.length>0&&action!=='reconcile')return 'Waiting for authoritative operation readback.';
 const qualification=session.project_state.input_mode_qualification?.[inputMode||session.project_state.input_mode||'leader'];
 if(action==='start'&&['component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind)&&qualification?.current===false&&!rawLeaderCollection(session,inputMode))
  return qualification.reason_code==='CURRENT_NATIVE_READBACK_REQUIRED'?
   'Studio needs a current native readback for this input mode. The saved calibration is retained. Open the attended station check.':
   qualification.reason||'Complete the current attended check for this input mode before preparing the attempt.';
 if(action==='confirm_attended_check'&&session.readiness.native_control_active===true)return 'Use STOP SO101 and wait for native closure before confirming this check.';
 if(action==='mark'&&(authority?.requires_writer_recording??true)&&session.recording.state!=='recording')return 'Placement observation requires its native recording.';
 if(action==='start_recording'&&session.readiness.native_control_active===false)return 'Enable native control explicitly before recording.';
 if(action==='start_recording'&&session.readiness.native_control_owned===false)return 'Start control for this attempt before recording. Another native owner cannot authorize this recording.';
 if(action===session.project_state.operator?.recommended_action?.action&&session.project_state.operator.recommended_action.blocked_reason)return session.project_state.operator.recommended_action.blocked_reason;
 if(action==='grant_relocation'&&session.project_state.phase_timing&&!session.project_state.phase_timing.ready)return session.project_state.phase_timing.reason;
 if(action==='confirm_attended_check'&&!values.attended)return 'Complete the attended check and confirm the selected native input mode and STOP.';
 if(action==='close_incomplete'&&!values.reason?.trim())return 'Describe what interrupted this attempt.';
 if(action==='freeze_study'&&!values.freeze_reviewed)return 'Review the qualified study release first.';
 return null;
}

export function argumentsFor(action:string,values:any,phase:string,sha:string,session:any,inputMode?:string) {
 const fields=session.project_state.operator?.observation_fields;
 const mode=inputMode||session.project_state.input_mode||'manual';
 if(action==='start'&&['component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind))return {input_mode:mode};
 if(action==='start_recording')return {explicit_user_start:true,...(session.robot_id==='so101'?{input_mode:mode}:{})};
 if(action==='begin_attended_check')return {input_mode:mode};
 if(action==='stop_recording')return {explicit_user_stop:true};
 if(action==='replace_attempt')return {reason_code:session.project_state.operator?.task_kind==='motor_demonstration'&&session.state==='complete'&&session.project_state.operator?.observed_outcome?.outcome!=='placement_succeeded'?'motor_development_retry':'technical_invalidity'};
 if(action==='confirm_attended_check')return {framing_tracking_stop_confirmed:values.attended===true,input_mode:mode};
 if(action==='reveal')return {outcome:values.terminal||'unknown',relations_preserved:values.preserved===true};
 if(action==='close_incomplete')return {reason:values.reason.trim()};
 if(action==='confirm_station')return {...Object.fromEntries(sightlines.map(key=>[key,values[key]===true])),framing_receipt_sha256:sha};
 if(['mark','observe_pilot'].includes(action)&&fields)return {...(action==='mark'?{phase}:{}),...Object.fromEntries(fields.map((field:any)=>{
  const value=values[field.name]??'unknown';
  return [field.argument||field.name,Object.hasOwn(field.argument_values||{},value)?field.argument_values[value]:value];
 }))};
 if(action==='observe_pilot')return {outcome:values.outcome,assistance:values.assistance};
 if(action==='mark')return {phase,assistance:values.assistance,placement_outcome:values.outcome,
  ...(phase==='relocation_closed'||session.project_state.phase_family==='F3'&&phase==='placement_closed'?{observed_change:values.observed_change}:{})};
 return {};
}

export const sightlines=['tank_sees_initial_and_final','rosmaster_sees_destinations','top_sees_final_relation','scene_remains_on_table'];
