import {Button} from '@/components/ui/button';
import {Card} from '@/components/ui/card';
import {ProjectScene} from './ProjectScene';

export function ProjectWorkflow({session,onSelectTask,busy}:any) {
 const operator=session.project_state.operator;
 if(!operator)return null;
 const phases=operator.ordered_phases.filter((phase:string)=>!['reset','retained'].includes(phase)||phase===operator.current_phase);
 return <Card className="project-workflow"><h3>{operator.task_kind==='technical_hardware_check'?'Smart Swarm / technical hardware check':operator.task_kind==='motor_demonstration'?'Smart Swarm / motor development':['component_pilot','station'].includes(operator.task_kind)?'Smart Swarm / SO101 pilot':'Smart Swarm / distributed story'}</h3>
  <div className="journey" aria-label="Project protocol phases">{phases.map((phase:string)=><span key={phase}
   aria-current={phase===operator.current_phase?'step':undefined} className={phase===operator.current_phase?'done':''}>{phase.replaceAll('_',' ')}</span>)}</div>
  {operator.parent_attempt_id&&<p>Replacement attempt {operator.attempt_number||2}. Original evidence remains retained.</p>}
  <p>{operator.task_kind.replaceAll('_',' ')} · Recorder: {operator.phase_authority.recorder} ·
   {operator.phase_authority.control_target?' Explicit native control required':' No new motion; await native readback'}</p>
  {operator.capture_state?.studio&&<p>Raw native recording saved. Scientific admission is checked separately.</p>}
  {operator.observed_outcome&&<p>Observed: {operator.observed_outcome.outcome.replaceAll('_',' ')} · {operator.observed_outcome.assistance.replaceAll('_',' ')}</p>}
  <ProjectScene operator={operator} revision={session.revision}/><OperationResult session={session}/><Review review={operator.review} kind={operator.task_kind}/><NextAttempt {...{operator,session,onSelectTask,busy}}/>
 </Card>;
}

function Review({review,kind}:any) {
 if(!review)return null;
 const label=kind==='motor_demonstration'?(review.motor_training_eligible===true?'Motor demonstration admitted':'Motor demonstration retained; admission pending'):review.status==='verified'?'Technical check passed':review.status==='pending_export'?'Raw recording retained; export check pending':'Attempt retained for review';
 return <div role="status"><strong>{label}</strong><p>{review.reason}</p>
  {review.classification&&<p>{review.classification.replaceAll('_',' ')}. Data admission does not establish a trained motor policy.</p>}</div>;
}

function NextAttempt({operator,session,onSelectTask,busy}:any) {
 const next=operator.next_eligible_task;
 const replacement=!!next?.parent_attempt_id;
 const reviewed=operator.task_kind==='station'||!!operator.review||replacement;
 const retained=operator.current_phase==='retained';
 if(!next?.task_id||next.task_id===session.task_id||!reviewed||retained&&!replacement)return null;
 return <div className="protocol-footer"><p>{next.reason} · {next.coverage_gap||'SO101 pilot'}</p>
  <Button variant="outline" disabled={busy||!!session.pending_work.length||!!session.recording.active}
   onClick={()=>onSelectTask(next.task_id)}>{replacement?'Open replacement attempt':'Open next attempt'}</Button></div>;
}

function OperationResult({session}:any) {
 const operations=session.project_state.homebrain_operations||[];
 const last=operations[0];
 if(!last||!['rejected','unknown'].includes(last.status))return null;
 return <div role="alert" className="notice warning"><strong>{last.status==='unknown'?'Operation needs reconciliation':'Step was not accepted'}</strong>
  <p>{last.message}</p></div>;
}
