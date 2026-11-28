import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { CameraTile } from '@/components/CameraTile';
import { NativeControl } from './NativeControl';
import { SessionActions, ViewpointReview } from './Workspace';
import { blocksNewControl } from './controlSession';
import { useStartControl } from './useStartControl';
import { DirectionControls } from './DirectionControls';

export function RobotControl({robot, session, retain, task, actions, openTask, control, onControlView}: any) {
  const reusable = session && !session.project_state.archive_inspection && ['selected','prepared','enabled','starting','recording','saving','checking'].includes(session.state);
  const current = reusable && session.robot_id === robot && session.project_id === 'demonstrations' ? session : null;
  useEffect(() => {onControlView(current?.session_id || null); return () => onControlView(null);}, [current?.session_id]);
  const start = useStartControl(robot, current, retain, control);
  const running = current && ['enabled', 'starting', 'recording'].includes(current.state);
  const blocked = !current && blocksNewControl(session);
  return <section className="operator-workspace" aria-label={`${robot.toUpperCase()} physical control`}>
    <div className="operator-bar"><div><h2>{robot.toUpperCase()} control</h2>
      <Badge variant={running ? 'default' : 'outline'}>{running ? 'Control running' : 'Not started here'}</Badge></div>
      {running ? <Button size="lg" variant="destructive" onClick={start.stop}>Stop control</Button> :
        <Button size="lg" disabled={start.busy || blocked || !!current?.pending_work.length}
          onClick={start.begin}>{start.busy ? start.phase : 'Start control'}</Button>}
    </div>
    {start.error && <div role="alert" className="notice error">{start.error}</div>}
    {blocked && <p>An existing attempt is active. <Button onClick={openTask}>Resume active session</Button></p>}
    {!!current?.blockers.length && <div role="alert" className="notice warning">{current.blockers.join(' · ')}</div>}
    <div className="operator-grid"><ControlCamera robot={robot} session={current}/><aside className="operator-panel">
      <h3>{running ? 'You have control' : 'Ready when you are'}</h3>
      <p>{robot === 'so101' ? 'Press Start control, then move the physical leader arm. The follower follows your hand.' :
        'Press Start control, then hold a direction below. Release to stop. You can also use WASD or a gamepad.'}</p>
      <DirectionControls robot={robot} control={control} enabled={!!running}/>
      <p className="muted">Switching robot or leaving the window releases control. STOP stays available above.</p>
      {current && <RecordingOptions session={current} task={task} control={control} actions={actions} openTask={openTask}/>}
    </aside></div>
  </section>;
}

function ControlCamera({robot, session}: any) {
  const [role, setRole] = useState('top');
  return <div className="operator-camera">{robot === 'so101' && <div className="operator-camera-tabs">
    <Button variant={role === 'top' ? 'secondary' : 'ghost'} onClick={() => setRole('top')}>Workspace camera</Button>
    <Button variant={role === 'wrist' ? 'secondary' : 'ghost'} onClick={() => setRole('wrist')}>Gripper camera</Button>
  </div>}<CameraTile key={`${robot}/${role}`} robot={robot} role={robot === 'so101' ? role : 'front'} refreshMs={200}
    recordingState={session?.recording.state || 'not recording'}/></div>;
}

function RecordingOptions({session, task, control, actions, openTask}: any) {
  return <details className="operator-recording"><summary>Record a dataset attempt</summary>
    <p>{task?.title || session.task_id}. Recording starts only when you choose Start recording.</p>
    <ViewpointReview session={session} onAction={actions.act} busy={actions.busy}/>
    {session.state !== 'prepared' && <SessionActions session={session} busy={actions.busy} onAction={actions.act} enableReady={control.connected}/>}
    <Button variant="ghost" onClick={openTask}>Full recording workspace</Button>
    <details><summary>Native input details</summary><NativeControl robot={session.robot_id} control={control}/></details>
  </details>;
}
