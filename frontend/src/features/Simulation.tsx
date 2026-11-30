import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { useSimulation } from './useSimulation';
import { SimulationRecording } from './SimulationRecording';
import { SimulationInput } from './SimulationInput';
import { RoomArrangement } from './RoomArrangement';
import { RvizViewer } from './RvizViewer';
import {ObservationCapture} from './ObservationCapture';
import {ReplayCatalog} from './ReplayViewer';

export function Simulation({robot}: {robot: string}) {
  const [kind, setKind] = useState('individual');
  const sim = useSimulation(robot, kind);
  const state = sim.state;
  async function switchWorld(next:string) {
    if(state&&!await sim.command('close'))return;
    setKind(next);
  }
  return <Card className="settings-card simulation">
    <div className="list-heading"><Badge variant="secondary">SIMULATION ONLY</Badge>
      <select value={kind} disabled={sim.busy||state?.recording||state?.finalizing} onChange={event => switchWorld(event.target.value)} aria-label="Simulation world">
        <option value="individual">Individual robot</option><option value="shared">Shared world</option>
      </select></div>
    <h2>Native MuJoCo · {activeRobot(state,kind,robot).toUpperCase()}</h2>
    {kind==='individual'&&state&&activeRobot(state,kind,robot)!==robot&&<p>{state.requested_profile?'Loading the native robot model…':`Select Take robot control to choose ${robot.toUpperCase()}.`}</p>}
    <p>Robot control uses the controls below. Camera navigation in the native 3D viewer changes only your view. Dynamics are not hardware calibrated.</p>
    {kind==='shared'&&<SceneChoice sim={sim}/>}
    <InteractionMode sim={sim}/>
    {kind==='shared'&&<SharedRobotChoice sim={sim}/>}
    <SimulationActions sim={sim} kind={kind}/>
    {state?.world_id&&state?.timeline_id&&!state.viewer_closed&&!state.requested_scene&&!state.requested_profile&&<RvizViewer robot={activeRobot(state,kind,robot)} simulation={{kind,world_id:state.world_id,timeline_id:state.timeline_id}}/>}
    <div className="simulation-layout"><div className="simulation-view"><NativeWorld state={state} kind={kind}/></div>
      <div className="simulation-tools">
        <SimulationRecording sim={sim}/>
        <SimulationInput sim={sim} robot={activeRobot(state,kind,robot)}/>
      </div></div>
    {(sim.error||state?.error) && <p role="alert">{sim.error||state.error}</p>}
    {state?.world_id&&!state.viewer_closed&&<SimulationSensors kind={kind} state={state}/>}
    <p className="muted">Camera navigation and typing release held input. Leaving or hiding the browser releases control; select Take robot control to reclaim it. Simulated evidence is separate from physical data.</p>
  </Card>;
}

function SimulationSensors({kind,state}:any) {
  const [open,setOpen]=useState(false);
  return <details onToggle={event=>setOpen(event.currentTarget.open)}><summary>Sensor MCAP · simulation diagnostics</summary>
    {open&&<><ObservationCapture key={`${kind}:${state.world_id}:${state.timeline_id}`} simulation={{kind,world_id:state.world_id,timeline_id:state.timeline_id}}/><ReplayCatalog/></>}
  </details>;
}

function NativeWorld({state,kind}:any) {
  if(!state||state.viewer_closing||state.viewer_closed)return <p className="muted">Open simulation to view the native world.</p>;
  if(state.requested_profile||state.requested_scene)return <p role="status">Loading the selected native model…</p>;
  return <><iframe key={`${kind}:${state.world_id||state.scene||state.profile||''}`} data-world-id={state.world_id||''} src={`/lab/viewer/${kind}/`} title="Native MuJoCo interactive 3D viewer"
    style={{width:'100%',height:'min(65vh,640px)',minHeight:360,border:0}} allow="cross-origin-isolated"/>
    {state.rgb&&<details><summary>Robot camera · {kind==='shared'?state.selected:state.profile}</summary>
      <img className="simulation-frame" src={`data:image/jpeg;base64,${state.rgb}`} alt="Native simulation robot camera"/></details>}</>;
}

function activeRobot(state:any,kind:string,fallback:string) {
  if(kind==='shared')return state?.selected||fallback;
  return ['so101','rosmaster','tank'].find(name=>state?.profile?.startsWith(name))||fallback;
}

function InteractionMode({sim}:any) {
  return <label>Interaction<select aria-label="Simulation interaction" value={sim.state?.interaction_mode||'playground_v1'}
    disabled={!sim.owned||sim.busy||!!(sim.state?.requested_profile||sim.state?.requested_scene)}
    onChange={event=>sim.command('mode',{interaction_mode:event.target.value})}>
    <option value="playground_v1">Open-ended playground</option><option value="bounded_task_v1">Bounded task episode</option>
  </select></label>;
}

function SceneChoice({sim}:any) {
  const labels:Record<string,string>={workshop:'Workshop',storage:'Storage',inspection:'Inspection'};
  return <><label>Scene<select aria-label="Simulation scene" value={sim.state?.requested_scene||sim.state?.scene||'workshop'} disabled={sim.busy||!sim.owned||!!sim.state?.requested_scene}
    onChange={event=>sim.command('scene',{scene:event.target.value})}>
    {Object.entries(sim.state?.scenes||{}).map(([name,row]:any)=><option key={name} value={name} disabled={!row.available}>
      {labels[name]||row.label}{row.available?'':` · ${row.reason}`}</option>)}
  </select></label>{sim.state?.scene?.startsWith('my-room-')&&<p className="muted">My Room uses reconstructed dimensions. Robot mounting poses and camera registration are provisional.</p>}
    <RoomArrangement sim={sim}/></>;
}

function SimulationActions({sim, kind}: any) {
  const actions = ['start', 'pause', 'reset', 'demonstrate', ...(kind === 'individual' ? [] : ['snapshot', 'restore']), 'close'];
  const names: Record<string, string> = {start: sim.state?'Take robot control':'Open simulation', pause: 'STOP simulation', close: 'Close simulation'};
  return <><p role="status">{sim.state?.viewer_closing?'Closing native simulation…':sim.busy?'Applying the native simulation action…':sim.state?.viewer_closed?'Viewer closed. Select Take robot control to inspect native status.':sim.viewPreparing?'Scene preview only. Select Take robot control before moving or recording.':sim.owned?'Robot control belongs to this page.':sim.state?'Robot control is released. Use Take robot control before moving or recording.':'Simulation is closed.'}</p>
    <div className="robot-tabs">{actions.map(action =>
    <Button key={action} variant={action==='pause'?'destructive':action === 'start' ? 'default' : 'outline'}
      disabled={(action==='demonstrate'&&sim.state?.scripted_expert_available===false)||(sim.busy&&!['pause','close'].includes(action)) || (!!(sim.state?.requested_profile||sim.state?.requested_scene)&&!['pause','close'].includes(action)) || (action==='close'&&(!sim.state||sim.state.recording||sim.state.finalizing)) || (action !== 'start' && action !== 'close' && !sim.owned && !(action==='pause'&&(sim.busy||sim.viewPreparing)))} onClick={() => sim.command(action)}>
      {names[action] || action.charAt(0).toUpperCase() + action.slice(1)}
    </Button>)}</div>{sim.state?.scripted_expert_available===false&&<p className="muted">Scripted demonstration is not qualified for this profile. Manual control and recording are available after taking control.</p>}</>;
}

function SharedRobotChoice({sim}:any) {
  return <label>Robot<select aria-label="Shared simulation robot" value={sim.state?.selected||'so101'}
    disabled={!sim.owned||sim.busy||!!sim.state?.requested_scene}
    onChange={event=>sim.command('select',{agent:event.target.value})}>
    {['so101','rosmaster','tank'].map(name=><option key={name} value={name}>{name.toUpperCase()}</option>)}
  </select></label>;
}
