import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { CameraGrid } from './CameraGrid';
import { NativeControl } from './NativeControl';
import { SessionActions, ViewpointReview } from './Workspace';
import { blocksNewControl, prepareControl } from './controlSession';

export function RobotControl({robot, session, retain, task, actions, openTask, control, onControlView}: any) {
  const reusable = session && !session.project_state.archive_inspection && !['complete', 'reviewed'].includes(session.state);
  const current = reusable && session.robot_id === robot && session.project_id === 'demonstrations' ? session : null;
  useEffect(() => {onControlView(current?.session_id || null); return () => onControlView(null);}, [current?.session_id]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function prepare() {
    if (busy) return;
    setBusy(true); setError('');
    try {await prepareControl(robot, retain);} catch (failure) {setError(String(failure));}
    finally {setBusy(false);}
  }
  return <section className="robot-control-workspace" aria-label={`${robot.toUpperCase()} physical control`}>
    <Card className="settings-card"><h2>Control {robot.toUpperCase()}</h2>
      <p><strong>1. Prepare control → 2. Enable control → 3. Operate.</strong> Recording is optional.</p>
      <p>Preparation checks the native devices. Motors stay disabled until you choose Enable control.</p>
      {error && <p role="alert">{error}</p>}
      {current ? <ControlSession session={current} task={task} control={control} actions={actions} openTask={openTask}/> :
        blocksNewControl(session) ? <><p>An existing session needs your attention before another robot can take control.</p>
          <Button onClick={openTask}>Resume active session</Button></> :
          <Button size="lg" disabled={busy} onClick={prepare}>{busy ? 'Preparing native devices…' : `Prepare ${robot.toUpperCase()} control`}</Button>}
    </Card>
    {current && <CameraGrid session={current} task={task}/>}
  </section>;
}

function ControlSession({session, task, control, actions, openTask}: any) {
  return <><Badge variant="outline">{session.state.replaceAll('_', ' ')}</Badge><p>{session.instruction}</p>
    {!!session.blockers.length && <p role="alert">{session.blockers.join(' · ')}</p>}
    <ViewpointReview session={session} onAction={actions.act} busy={actions.busy}/>
    {session.permitted_actions.length ? <SessionActions session={session} busy={actions.busy} onAction={actions.act}
      enableReady={control.connected} prepareLabel="Prepare control"/> : <p>Waiting for the native session readback…</p>}
    <NativeControl robot={session.robot_id} control={control}/>
    {session.state === 'prepared' && !control.connected && <p>Connecting the input link. Keep this page focused to enable control.</p>}
    {session.state === 'enabled' && <Button variant="outline" onClick={control.clear}>Disable control</Button>}
    <p className="muted">Optional recording task: {task?.title || session.task_id}. A prepared session does not start recording.</p>
    <Button variant="ghost" onClick={openTask}>Open full task & recording workspace</Button>
  </>;
}
