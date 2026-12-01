import { useEffect,useState } from 'react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { CameraTile } from '@/components/CameraTile';
import { NativeControl } from './NativeControl';
import { SessionActions, ViewpointReview } from './Workspace';
import { blocksNewControl } from './controlSession';
import { useStartControl } from './useStartControl';
import { DirectionControls } from './DirectionControls';
import { RecordingStatus } from './RecordingStatus';
import { LidarReadings } from './LidarReadings';
import {InputMode,useInputMode} from './So101Control';
import {RecordingDataset} from './RecordingDataset';
import {StudioPreview} from './StudioPreview';
import {TankPreview} from './TankPreview';

export function RobotControl({robot, session, retain, task, actions, openTask, control, onControlView,controlSession,retainControl,onView,controlActions,view,motionReason,onStationaryRecord}: any) {
  const current = session?.robot_id === robot && ['demonstrations','manual-control'].includes(session.project_id) ? session : null;
  const active = controlSession?.robot_id===robot ? controlSession : current;
  useEffect(() => {onControlView(active?.session_id || null); return () => onControlView(null);}, [active?.session_id]);
  const [inputMode,setInputMode]=useInputMode(active);
  const [datasetChoice,setDatasetChoice]=useState<any>();
  const start = useStartControl(robot, active, retainControl||retain, control,inputMode,datasetChoice);
  const running = !motionReason&&active&&active.readiness?.native_control_active!==false&&['enabled', 'starting', 'recording'].includes(active.state);
  const blocked = (!active && blocksNewControl(session)) || ['incomplete','unknown'].includes(active?.state);
  return <section className="operator-workspace" aria-label={`${robot.toUpperCase()} physical control`}>
    <div className="operator-bar"><div><h2>{robot.toUpperCase()} control</h2>
      <Badge variant={running ? 'default' : 'outline'}>{running ? 'Control running' : 'Not started here'}</Badge></div>
      <div className="operator-primary">{running ? <Button size="lg" variant="destructive" onClick={start.stop}>Stop control</Button> :
        <Button size="lg" disabled={!!motionReason||start.busy || blocked || !!active?.pending_work.length}
          onClick={start.begin}>{start.busy ? start.phase : 'Start control'}</Button>}
        {motionReason?<Button size="lg" onClick={onStationaryRecord}>Record stationary sensors</Button>:
          <RecordButtons session={active||current} running={!!running} start={start} actions={actions} control={control}/>}</div>
    </div>
    {start.error && <div role="alert" className="notice error">{start.error}</div>}
    {motionReason&&<p role="status">{motionReason}</p>}
    {blocked && <p>An existing attempt is active. <Button onClick={openTask}>Resume active session</Button></p>}
    {!!current?.blockers.length && <div role="alert" className="notice warning">{current.blockers.join(' · ')}</div>}
    <div className="operator-grid"><ControlCamera robot={robot} session={active||current} onView={onView} role={view?.camera_role||'top'}/><aside className="operator-panel">
      <h3>{running ? 'You have control' : 'Ready when you are'}</h3>
      {robot==='so101'&&<InputMode mode={inputMode} setMode={(value:string)=>{control.clearInputs();setInputMode(value);}} enabled={!!running} busy={start.busy}/>}
      <p>{robot === 'so101' ? 'Choose the input mode, then press Start control. Hold a joint button in touch mode; move the physical leader in leader mode.' :
        'Press Start control, then hold a direction below. Release to stop. You can also use WASD or a gamepad.'}</p>
      <DirectionControls robot={robot} control={control} enabled={!!running}/>
      <LidarReadings robot={robot} compact/>
      <NativeControl robot={robot} control={control} enabled={!!running} session={active||current} mode={running?active.project_state.input_mode:inputMode}/>
      {robot==='so101'&&<RecordingDataset value={datasetChoice} onChange={setDatasetChoice}
        disabled={start.busy||!!active&&!active.project_state.control_only&&!active.permitted_actions.includes('prepare_session')}
        bound={active?.project_state.recording_dataset}/>}
      <p className="muted">Switching robot or leaving the window releases control. STOP stays available above.</p>
    </aside></div>
    {!motionReason&&(active||current) && <RecordingOptions session={active||current} task={task} control={control} actions={active?.project_state.control_only?(controlActions||actions):actions} openTask={openTask} start={start} {...{inputMode,datasetChoice}}/>}
    {!motionReason&&current && active?.session_id!==current.session_id && <RecordingOptions session={current} task={task} control={control} actions={actions} openTask={openTask} start={start} {...{inputMode,datasetChoice}}/>}
  </section>;
}

function ControlCamera({robot, session,onView,role = 'top'}: any) {
  function switchView(value:string) {onView?.({robot_id:robot,camera_role:value,route:'Robots',section:'control'});}
  return <div className="operator-camera">{robot==='so101'&&<StudioPreview recording={session?.recording.active}/>}{robot==='tank'&&<TankPreview/>}{robot === 'so101' && <div className="operator-camera-tabs">
    <Button variant={role === 'top' ? 'secondary' : 'ghost'} onClick={() => switchView('top')}>Workspace camera</Button>
    <Button variant={role === 'wrist' ? 'secondary' : 'ghost'} onClick={() => switchView('wrist')}>Gripper camera</Button>
  </div>}<CameraTile key={`${robot}/${role}`} robot={robot} role={robot === 'so101' ? role : 'front'} refreshMs={200}
    recordingState={session?.recording.state || session?.recording.phase || (session?.recording.recording ? 'recording' : 'not recording')}/></div>;
}

function RecordingOptions({session, task, control, actions, openTask, start,inputMode,datasetChoice}: any) {
  return <section className="operator-recording" aria-label="Recording and retained review"><h3>Record a dataset attempt</h3>
    <p>{session.project_state.control_only ? 'Manual control creates no dataset. Record begins a native development demonstration.' : task?.title || session.task_id}</p>
    <RecordingStatus session={session}/>
    <ViewpointReview session={session} task={task} onAction={actions.act} busy={actions.busy}/>
    {session.state==='complete' && <Button onClick={openTask}>Choose next recording</Button>}
    {!['enabled','starting','recording','prepared','complete'].includes(session.state) &&
      <SessionActions session={session} busy={actions.busy} onAction={actions.act} enableReady={control.connected} nextLabel={session.project_state.control_only?'Close control session':'Next task'} {...{inputMode,datasetChoice}}/>}
    {!!session.receipts.length && <p>Attempt retained · {session.state.replaceAll('_',' ')} · {session.receipts.length} native receipts</p>}
    <Button variant="ghost" onClick={openTask}>Full recording workspace</Button>
  </section>;
}

function RecordButtons({session,running,start,actions,control}:any) {
  if(session && !session.project_state.control_only && session.permitted_actions.some((action:string)=>['start_recording','finish_recording'].includes(action))) {
    return <SessionActions session={session} busy={actions.busy} onAction={actions.act} enableReady={control.connected}/>;
  }
  return <Button size="lg" disabled={!running||start.busy||!session?.project_state.control_only} onClick={start.record}>Record</Button>;
}
