import { useEffect,useState } from 'react';
import { ArrowRight, CheckCircle2, Circle, LoaderCircle, SlidersHorizontal } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { NativeControl } from './NativeControl';
import {Progress} from './Progress';
import {ProjectWorkflow} from './ProjectWorkflow';
import { ProjectAction } from './ProjectAction';
import { RecordingStatus } from './RecordingStatus';
import { CameraGrid } from './CameraGrid';
import {DirectionControls} from './DirectionControls';
import {InputMode,useInputMode,inputModeLocked} from './So101Control';
import {RecordingDataset} from './RecordingDataset';
import { type Session, type Task } from '@/lib/api';
const labels: Record<string, string> = {
  prepare_session: 'Prepare session', enable_control: 'Enable control', start_recording: 'Start recording',
  finish_recording: 'Finish recording', confirm_outcome: 'Confirm outcome', next_task: 'Next task',
  retry_validation: 'Retry validation', reconcile: 'Reconcile native state',
};

export function Workspace({ session, task, control, busy, onAction,onSelectTask }: any) {
  const [inputMode,setInputMode]=useInputMode(session);
  const [datasetChoice,setDatasetChoice]=useState<any>();
  useEffect(()=>setDatasetChoice(undefined),[session.session_id]);
  return <div className="workspace">
    <div className="section-heading"><div>
      <div className="eyebrow">{session.project_id === 'smart-swarm' ? 'SMART SWARM' : 'DEVELOPMENT COLLECTION'}</div>
      <h1>{task?.title || session.task_id}</h1>
    </div><Diagnostics session={session}/></div>
    {session.project_state.operator?<ProjectWorkflow {...{session,onSelectTask,busy}}/>:<Journey session={session}/>}
    {session.project_state.operator&&session.project_state.operator.task_kind!=='technical_hardware_check'&&<Progress project={session.project_id} scope={session.project_state.operator.task_kind==='station'?'component_pilot':session.project_state.operator.task_kind==='motor_demonstration'?'motor_development':session.project_state.operator.task_kind} revision={session.revision}/>}
    <Card className="instruction"><div><span className="eyebrow">CURRENT INSTRUCTION</span>
      <h2>{session.instruction}</h2>
      <p>{session.robot_id.toUpperCase()} · {task?.control_profile || 'Project native profile'} ·
        {control.connected ? ' Browser control link connected' : ' Control link disconnected'}</p>
    </div></Card>
    {!!session.blockers.length && <div role="alert" className="notice warning">
      {session.blockers.join(' · ')}{session.recovery && <p>{session.recovery}</p>}
    </div>}
    <ViewpointReview session={session} task={task} onAction={onAction} busy={busy}/>
    <RecordingStatus session={session}/><CameraGrid session={session} task={task}/>
    {session.robot_id==='so101'&&['station','component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind)&&!controlPermitted(session)&&
      <PreparationInputMode {...{session,inputMode,setInputMode,busy}}/>}
    <div className="workspace-bottom"><Setup task={task}/>{controlPermitted(session)?<ControlCard {...{session,control,inputMode,setInputMode,busy}}/>:<Card><p>No new motion in this phase. Wait for native save and STOP readback. STOP remains available.</p></Card>}</div>
    {session.robot_id==='so101'&&session.project_id==='demonstrations'&&task?.dataset_intent==='human_motor_demonstration'&&
      <RecordingDataset value={datasetChoice} onChange={setDatasetChoice} disabled={busy||!session.permitted_actions.includes('prepare_session')}
        bound={session.project_state.recording_dataset}/>}
    {session.project_id === 'smart-swarm' ? <>
      {controlPermitted(session)&&<ProjectControlStart {...{session,control,busy,onAction,inputMode}}/>}
      <ProjectAction session={session} busy={busy} onAction={onAction} inputMode={inputMode} onSelectTask={onSelectTask}/>
    </> : <SessionActions key={session.session_id} session={session} busy={busy} onAction={onAction} enableReady={control.connected} inputMode={inputMode} datasetChoice={datasetChoice}/>}
  </div>;
}

function ProjectControlStart({session,control,busy,onAction,inputMode}:any) {
 const reason=projectControlReason(session,control,inputMode);
 const active=session.readiness.native_control_active===true;
 return <div><Button variant="outline" disabled={busy||!!reason||active||!!session.recording.active||!!session.pending_work.length}
  onClick={()=>onAction('enable_control',{input_mode:inputMode})}>{active?'Native control enabled':'Start control'}</Button>
  {!active&&reason&&<p role="status">{reason}</p>}</div>;
}

function PreparationInputMode({session,inputMode,setInputMode,busy}:any) {
 const station=session.project_state.operator?.task_kind==='station';
 if(!station&&!session.permitted_actions.includes('start'))return null;
 return <Card className="control-card"><h3>{station?'Attended control check':'Recording input mode'}</h3>
  <InputMode mode={inputMode} setMode={setInputMode} enabled={session.readiness.native_control_active===true||inputModeLocked(session)} busy={busy}/>
  <p>{station?'Capture the current views, then begin a new check for the selected input mode.':
   'Choose the input mode before Prepare attempt. Each mode keeps its own attended check.'}</p></Card>;
}

function projectControlReason(session:any,control:any,inputMode?:string) {
 if(['component_pilot','motor_demonstration'].includes(session.project_state.operator?.task_kind)&&session.project_state.input_mode_bound===false)return 'Prepare this pilot in the selected input mode before Start control.';
 if(!Number.isInteger(session.readiness.native_stop_generation))return 'Waiting for the native STOP generation before Start control.';
 if(!control.connected||!control.ready?.())return 'Keep this workspace focused and wait for its control lease before Start control.';
 const capabilities=control.native?.manual||session.readiness.manual;
 const mode=inputMode||session.project_state.input_mode||session.project_state.operator?.input_mode?.selected||'leader';
 if(session.robot_id==='so101'&&mode!=='leader'&&!capabilities?.joints?.length)return 'Waiting for native SO101 joint capabilities before Start control.';
 return null;
}

function Journey({ session }: any) {
  const phases = ['Prepare', 'Control', 'Record', 'Save', 'Review'];
  const stages: Record<string, number> = {selected: 0, prepared: 1, enabled: 2, starting: 2, recording: 2,
    saving: 3, checking: 3, saved: 4, needs_review: 4, reviewed: 4, complete: 4};
  const index = stages[session.state] ?? 0;
  return <div className="journey">{phases.map((phase, i) =>
    <span key={phase} className={i <= index ? 'done' : ''}>
      {i < index ? <CheckCircle2 size={15}/> : <Circle size={15}/>} {phase}
    </span>)}<Badge variant="secondary">{session.state.replaceAll('_', ' ')}</Badge>
  </div>;
}

function ControlCard({session, control,inputMode,setInputMode,busy}: any) {
  const enabled=session.project_state.operator?
    session.readiness.native_control_active===true&&session.readiness.native_control_owned===true:
    ['enabled','starting','recording'].includes(session.state)||session.readiness.native_control_active===true;
  return <Card className="control-card"><span className="eyebrow">HUMAN CONTROL TARGET</span>
    <h3>{session.robot_id.toUpperCase()}</h3>
    {session.robot_id==='so101'&&<InputMode mode={inputMode} setMode={(value:string)=>{control.clearInputs();setInputMode(value);}} enabled={enabled||session.readiness.native_control_active===true||inputModeLocked(session)} busy={busy}/>}
    {session.readiness.native_control_active===true&&session.readiness.native_control_owned===false&&
      <p role="status">Another native owner controls this arm. Release that owner before starting this task.</p>}
    <p>Enable explicitly, then hold a direction or use the keyboard/gamepad. Keep this view focused.</p>
    <DirectionControls robot={session.robot_id} control={control} enabled={enabled}/>
    <NativeControl robot={session.robot_id} control={control} enabled={enabled} session={session} mode={enabled?session.project_state.input_mode:inputMode}/>
  </Card>;
}

export function SessionActions({session, busy, onAction, enableReady = true, prepareLabel = 'Prepare session',nextLabel = 'Next task',inputMode,datasetChoice}: any) {
  const [outcome, setOutcome] = useState('unknown');
  const [assisted, setAssisted] = useState(false);
  const primary = session.permitted_actions.find((action: string) => action !== 'retry_validation') || session.permitted_actions[0];
  const arguments_ = ['prepare_session','enable_control'].includes(primary)&&session.robot_id==='so101'?{input_mode:inputMode||'manual'}:
    primary === 'confirm_outcome' ? {outcome, assisted} : {outcome: outcome === 'unknown' ? 'aborted' : outcome, assisted};
  return <div className="action-bar"><div>
    <strong>{session.receipts.length ? 'Native evidence retained' : 'Local native recording'}</strong>
    <small>Raw save and scientific acceptance are separate.</small>
  </div>
    {['finish_recording', 'confirm_outcome'].includes(primary) && <div className="outcome">
      <select aria-label="Observed outcome" value={outcome} onChange={event => setOutcome(event.target.value)}>
        <option value="unknown">Unknown outcome</option><option value="success">Observed success</option><option value="failure">Observed failure</option>
      </select><label><input type="checkbox" checked={assisted} onChange={event => setAssisted(event.target.checked)}/> Assisted</label>
    </div>}
    {primary ? <Button size="lg" disabled={busy || (primary === 'enable_control' && !enableReady)} onClick={() => onAction(primary,
      {...arguments_,...(primary==='prepare_session'&&datasetChoice?{dataset_choice:datasetChoice}:{})})}>
      {busy ? <LoaderCircle className="spin" size={16}/> : <ArrowRight size={16}/>} {primary === 'prepare_session' ? prepareLabel : primary==='next_task'?nextLabel:labels[primary] || primary.replaceAll('_', ' ')}
    </Button> : <span className="pending"><LoaderCircle className="spin" size={17}/> Waiting for native readback</span>}
  </div>;
}

function Setup({ task }: {task?: Task}) {
  return <Card className="setup-card"><span className="eyebrow">SCENE SETUP</span>
    {task?.setup_media?.length ? <img className="project-setup-media"
      src={`/api/lab/v1/project-media/${task.project_id}/${task.setup_media[0]}`} alt="Project station setup"/> : <LayoutGuide/>}
    <p className="muted">Layout guide · positions require attended verification</p>
    <ul>{task?.setup.map((step, i) => <li key={i}>{step}</li>)}</ul>
  </Card>;
}

function LayoutGuide() {
  return <div className="setup-diagram" aria-label="Workspace setup diagram">
    <div className="diagram-camera">TOP VIEW ↓</div><div className="diagram-object">Object</div>
    <div className="diagram-target">Target</div><div className="diagram-arm">Native robot workspace</div>
  </div>;
}

function Diagnostics({ session }: {session: Session}) {
  return <Dialog><DialogTrigger asChild><Button variant="outline" size="sm"><SlidersHorizontal size={14}/> Evidence</Button></DialogTrigger>
    <DialogContent className="evidence-dialog"><DialogHeader><DialogTitle>Native evidence & recovery</DialogTitle></DialogHeader>
      <p>Session revision {session.revision}. Receipts retain native ownership and provenance.</p>
      <pre>{JSON.stringify({native_ids: session.native_ids, readiness: session.readiness, recording: session.recording,
        receipts: session.receipts, pending: session.pending_work}, null, 2)}</pre>
    </DialogContent>
  </Dialog>;
}

export function ViewpointReview({session, task, onAction, busy}: any) {
  const [checked, setChecked] = useState(false);
  const geometry = session.project_state.overview_geometry || {};
  useEffect(()=>setChecked(false),[geometry.revision,geometry.change_id]);
  if(session.project_id==='demonstrations'&&session.robot_id==='so101'&&task?.dataset_intent==='human_motor_demonstration')return null;
  const pilot=['component_pilot','technical_hardware_check','motor_demonstration'].includes(session.project_state.operator?.task_kind)||session.task_id.startsWith('component-pilot-');
  if ((session.robot_id!=='so101' && session.project_id!=='smart-swarm') || !geometry.requires_recheck ||
    (geometry.generic_reviewed_revision === geometry.revision && geometry.generic_reviewed_change_id === geometry.change_id)) return null;
  return <Card className="settings-card"><h3>Workspace references need recheck</h3>
    <p>Spatial assumptions were invalidated. Keep pickup, release, target and fixed references visible.</p>
    {session.project_state.operator?.task_kind==='station' ?
      <p>Follow the attended station check below. Verify current framing, native following and STOP. Distributed witness sightlines remain unqualified.</p> :
      session.project_id === 'smart-swarm' && !pilot ? <p>Finish and retain an interrupted attempt, then capture and confirm the station again.</p> : <>
      <label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)}/>
        I checked the current camera framing.</label>
      <Button disabled={!checked || busy} onClick={() => onAction('review_viewpoint', {framing_checked: true,
        geometry:{revision:geometry.revision??null,change_id:geometry.change_id??null}})}>Confirm reframed view</Button>
    </>}
  </Card>;
}

export function controlPermitted(session:any) {
 const authority=session.project_state.operator?.phase_authority;
 return !authority||authority.control_target===session.robot_id;
}

export function controlConnected(session:any) {
 return controlPermitted(session)||(session.project_id==='smart-swarm'&&session.state==='save'&&
  (session.recording.active||session.recording.state==='saving'));
}
