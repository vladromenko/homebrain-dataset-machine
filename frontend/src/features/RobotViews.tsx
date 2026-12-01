import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ControllerReadings } from './ControllerReadings';
import { LidarReadings } from './LidarReadings';
import { Simulation } from './Simulation';
import { RobotControl } from './RobotControl';
import { api, lab } from '@/lib/api';
import { blocksNewControl, prepareControl } from './controlSession';
import {ObservationCapture} from './ObservationCapture';
import {ReplayCatalog} from './ReplayViewer';
import {RvizViewer} from './RvizViewer';

export function RobotViews({overview, session, retain, task, actions, openTask, control, onControlView,controlSession,retainControl,onView,clearControl,controlActions,view}: any) {
  const robot = view?.robot_id || 'so101';
  const [tab,setTab] = useState('control');
  const [error,setError] = useState('');
  const [focusWorkspace,setFocusWorkspace]=useState<'simulation'|'control'|null>(null);
  useEffect(()=>{if(focusWorkspace){scrollWorkspace(focusWorkspace);setFocusWorkspace(null);}},[focusWorkspace]);
  async function choose(id: string, mode: string) {
    const stationary=mode==='record'&&overview?.motion_policy?.robots?.[id]?.motion_allowed===false;
    setTab(stationary?'sensors':mode==='record' ? 'control' : mode);setError('');
    setFocusWorkspace(mode==='simulation'?'simulation':mode==='control'||mode==='record'?'control':null);
    onView?.({robot_id:id,camera_role:id==='so101'?'top':'front',route:mode==='simulation'?'Simulation':'Robots',section:stationary?'sensors':mode==='record'?'control':mode});
    if(stationary)return;
    if(mode==='record' && controlSession?.robot_id===id && controlSession.state==='enabled') return;
    if (mode==='record' && !(session?.robot_id===id && session.project_id==='demonstrations' && session.state!=='complete')) {
      if (blocksNewControl(session)) {setError('Resume or reconcile the retained attempt before opening a new recording.');return;}
      clearControl?.();try {await prepareControl(id,retain);} catch (failure) {setError(String(failure));}
    }
  }
  const capability = overview?.robots.find((row: any) => row.robot_id === robot);
  return <div className="projects"><div className="eyebrow">ROBOT WORKSPACE</div><h1>Choose your robot</h1>
    <RobotEntries overview={overview} choose={choose}/>
    {error && <div role="alert" className="notice error">{error}</div>}
    {session && <div className="resume"><span>Retained attempt: {session.robot_id.toUpperCase()} · {session.state.replaceAll('_',' ')}</span>
      <Button variant="outline" onClick={openTask}>Resume current attempt</Button></div>}
    <Tabs value={tab} onValueChange={value=>choose(robot,value)}><TabsList>
      <TabsTrigger value="control">Control</TabsTrigger><TabsTrigger value="sensors">Sensors & models</TabsTrigger>
      <TabsTrigger value="simulation">Simulation</TabsTrigger></TabsList>
      <TabsContent value="control"><RobotControl key={robot} robot={robot} session={session} retain={retain}
        task={task} actions={actions} openTask={openTask} control={control} onControlView={onControlView}
        controlSession={controlSession} retainControl={retainControl} onView={onView} controlActions={controlActions} view={view}
        motionReason={overview?.motion_policy?.robots?.[robot]?.motion_allowed===false?overview.motion_policy.robots[robot].reason:null} onStationaryRecord={()=>choose(robot,'record')}/>
        <details><summary>Robot capabilities & native recovery</summary><Capability robot={robot} capability={capability}/></details></TabsContent>
      <TabsContent value="sensors"><Sensors robot={robot} capability={capability} charging={overview?.motion_policy?.robots?.[robot]?.motion_allowed===false}/></TabsContent>
      <TabsContent value="simulation"><Simulation key={robot} robot={robot}/></TabsContent>
    </Tabs>
  </div>;
}

function scrollWorkspace(mode:string) {
  const node=mode==='simulation'?document.querySelector('.simulation'):
    document.querySelector('.observation-capture')||document.querySelector('.operator-workspace');
  node?.scrollIntoView({block:'start'});
}

function RobotEntries({overview,choose}: any) {
  return <div className="robot-entry-grid">{['so101','rosmaster','tank'].map(id => {
    const robot = overview?.robots.find((row: any) => row.robot_id===id);
    const fresh = robot?.cameras.some((camera: any) => camera.connected && camera.age_ms<500);
    return <Card key={id} className="robot-entry"><h2>{id.toUpperCase()}</h2>
      <p>{robot?.state==='available' ? 'Native service connected' : 'Native service unavailable'} · {fresh ? 'Fresh camera' : 'Camera checked on Start'}</p>
      <div><Button size="sm" onClick={() => choose(id,'control')}>Control</Button><Button size="sm" variant="outline" onClick={() => choose(id,'record')}>Record</Button>
        <Button size="sm" variant="ghost" onClick={() => choose(id,'sensors')}>Sensors</Button>
        <Button size="sm" variant="ghost" onClick={() => choose(id,'simulation')}>Simulation</Button></div>
    </Card>;
  })}</div>;
}

function Capability({robot, capability}: any) {
  return <Card className="settings-card"><Badge variant="outline">PHYSICAL · {capability?.native_owner}</Badge>
    <h2>{robot.toUpperCase()} capabilities</h2>
    <p>Inputs: {capability?.inputs.join(' · ')}</p><p>Recorder: {capability?.recorders.join(' · ')}</p>
    <p className="muted">Unsupported: {capability?.unsupported.join(' · ')}</p>
    <details><summary>Advanced native recovery consoles</summary>
      <p><a href="http://homebrain.local:8020" target="_blank" rel="noreferrer">Studio native console</a> ·{' '}
        <a href="http://homebrain.local:8030" target="_blank" rel="noreferrer">Explorer native console</a> ·{' '}
        <a href="http://homebrain.local:8030/fleet/live" target="_blank" rel="noreferrer">Native ROS2 observations</a></p>
      <p>These are the existing local network services with their original access checks.</p>
    </details>
  </Card>;
}

function Sensors({robot, capability,charging}: any) {
  const [hub, setHub] = useState<any>(null);
  useEffect(() => {
    const refresh = () => api(`${lab}/sensors`).then(setHub).catch(error => setHub({error: String(error)}));
    refresh(); const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, []);
  const observed = hub?.data?.robots?.[robot];
  return <div className="sensor-grid"><Card className="settings-card"><h2>Native sensor workspace</h2><RvizViewer robot={robot}/></Card>{robot!=='so101'&&<><ObservationCapture charging={charging}/><ReplayCatalog/></>}<LidarReadings robot={robot}/><Card className="settings-card"><h2>Sensor & model provenance</h2>
    {capability?.cameras.map((camera: any) => <p key={camera.role}><strong>{camera.role}</strong> · {camera.source} ·
      {camera.age_ms == null ? ' Freshness readback required' : ` ${Math.round(camera.age_ms)} ms`}</p>)}
    <p>World transform: unknown until measured calibration is supplied.</p>
    <p>{robot === 'tank' ? 'Tank state is a previous command estimate. Wheel odometry is unavailable.' :
      'Measured feedback and command targets retain their native meanings.'}</p>
    <p>MuJoCo geometry: existing native CAD/model. Dynamics: simulated and uncalibrated.</p>
    <details><summary>Configured native profile parameters</summary>
      <p>These settings are configured by the native owner; they are not measured physical/model calibration.</p>
      <pre>{JSON.stringify(capability?.sensors || [], null, 2)}</pre>
    </details>
  </Card><Card className="settings-card"><h2>Namespaced ROS2 observations</h2>
    <p>Read-only · domain 73 · native source clocks · no motor commands</p>
    {observed ? <SensorTable observed={observed}/> : <p>{hub?.error || 'No namespaced observation is currently available for this robot.'}</p>}
    <details><summary>Native diagnostics</summary><pre>{JSON.stringify(hub, null, 2)}</pre></details>
  </Card><ControllerReadings readback={hub?.controller_readbacks?.[robot]}/></div>;
}

function SensorTable({observed}: any) {
  return <table><thead><tr><th>Stream</th><th>Frame</th><th>Age</th></tr></thead>
    <tbody>{Object.entries(observed.ages_s || {}).map(([name, age]: any) => <tr key={name}>
      <td>{name}</td><td>{observed.source_frames?.[name] || 'unknown'}</td>
      <td>{age == null ? 'unavailable' : `${Number(age).toFixed(2)} s${age > .5 ? ' · stale' : ''}`}</td>
    </tr>)}</tbody>
  </table>;
}
