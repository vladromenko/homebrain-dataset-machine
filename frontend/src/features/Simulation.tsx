import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { useSimulation } from './useSimulation';
import { SimulationRecording } from './SimulationRecording';
import { SimulationInput } from './SimulationInput';

export function Simulation({robot}: {robot: string}) {
  const [kind, setKind] = useState('individual');
  const sim = useSimulation(robot, kind);
  const state = sim.state;
  return <Card className="settings-card simulation">
    <div className="list-heading"><Badge variant="secondary">SIMULATION ONLY</Badge>
      <select value={kind} onChange={event => setKind(event.target.value)} aria-label="Simulation world">
        <option value="individual">Individual robot</option><option value="shared">Shared world</option>
      </select></div>
    <h2>Native MuJoCo · {activeRobot(state,kind,robot).toUpperCase()}</h2>
    {state&&activeRobot(state,kind,robot)!==robot&&<p>{state.requested_profile?'Loading the native robot model…':`Select Take robot control to choose ${robot.toUpperCase()}.`}</p>}
    <p>Robot control uses the controls below. Camera navigation in the native 3D viewer changes only your view. Dynamics are not hardware calibrated.</p>
    {kind==='shared'&&<SceneChoice sim={sim}/>}
    {kind==='individual'&&<InteractionMode sim={sim}/>}
    <SimulationActions sim={sim} kind={kind}/>
    <div className="simulation-layout"><div className="simulation-view"><NativeWorld state={state} kind={kind}/></div>
      <div className="simulation-tools">
        {kind==='individual'&&<SimulationRecording sim={sim}/>}
        {kind==='shared'&&<p>Interactive shared-world recording is not available yet.</p>}
        {kind==='individual'?<SimulationInput sim={sim} robot={robot}/>:<Targets sim={sim} kind={kind} robot={robot}/>}
      </div></div>
    {(sim.error||state?.error) && <p role="alert">{sim.error||state.error}</p>}
    <p className="muted">Camera navigation and typing release held input. Leaving or hiding the browser releases control; select Take robot control to reclaim it. Simulated evidence is separate from physical data.</p>
  </Card>;
}

function NativeWorld({state,kind}:any) {
  if(!state||state.viewer_closing||state.viewer_closed)return <p className="muted">Open simulation to view the native world.</p>;
  return <><iframe key={`${kind}:${state.scene||state.profile||''}`} src={`/lab/viewer/${kind}/`} title="Native MuJoCo interactive 3D viewer"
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
    disabled={!sim.owned||sim.busy||!!sim.state?.requested_profile}
    onChange={event=>sim.command('mode',{interaction_mode:event.target.value})}>
    <option value="playground_v1">Open-ended playground</option><option value="bounded_task_v1">Bounded task episode</option>
  </select></label>;
}

function SceneChoice({sim}:any) {
  const labels:Record<string,string>={workshop:'Workshop',storage:'Storage',inspection:'Inspection'};
  return <label>Scene<select aria-label="Simulation scene" value={sim.state?.requested_scene||sim.state?.scene||'workshop'} disabled={sim.busy||!sim.owned||!!sim.state?.requested_scene}
    onChange={event=>sim.command('scene',{scene:event.target.value})}>
    {Object.entries(sim.state?.scenes||{}).map(([name,row]:any)=><option key={name} value={name} disabled={!row.available}>
      {labels[name]||row.label}{row.available?'':` · ${row.reason}`}</option>)}
  </select></label>;
}

function SimulationActions({sim, kind}: any) {
  const actions = ['start', 'pause', 'reset', 'demonstrate', ...(kind === 'individual' ? [] : ['snapshot', 'restore']), 'close'];
  const names: Record<string, string> = {start: sim.state?'Take robot control':'Open simulation', pause: 'STOP simulation', close: 'Close simulation'};
  return <><p role="status">{sim.state?.viewer_closing?'Closing native simulation…':sim.state?.viewer_closed?'Viewer closed. Select Take robot control to inspect native status.':sim.owned?'Robot control belongs to this page.':sim.state?'Robot control is released. Use Take robot control before moving or recording.':'Simulation is closed.'}</p>
    <div className="robot-tabs">{actions.map(action =>
    <Button key={action} variant={action==='pause'?'destructive':action === 'start' ? 'default' : 'outline'}
      disabled={sim.busy || (!!(sim.state?.requested_profile||sim.state?.requested_scene)&&!['pause','close'].includes(action)) || (action==='close'&&(!sim.state||sim.state.recording||sim.state.finalizing)) || (action !== 'start' && action !== 'close' && !sim.owned)} onClick={() => sim.command(action)}>
      {names[action] || action.charAt(0).toUpperCase() + action.slice(1)}
    </Button>)}</div></>;
}

function Targets({sim, kind, robot}: any) {
  const state = sim.state;
  const view = kind === 'individual' ? state : state?.world?.robots?.[robot];
  const limits = view?.limits;
  if (!limits || !sim.owned || state?.requested_profile || state?.requested_scene || activeRobot(state,kind,robot)!==robot) return null;
  const initial = kind === 'individual' ? state.target : robot === 'so101' ? view.observation : limits[0].map(() => 0);
  return <div className="sim-targets"><h3>Manual model targets</h3>
    <p>Adjust a channel and hold Apply targets.</p>
    {limits[0].map((low: number, index: number) => <label key={index}>Channel {index + 1}
      <input type="range" min={low} max={limits[1][index]} step={(limits[1][index] - low) / 200}
        defaultValue={initial?.[index] ?? 0} onChange={event => sim.setTarget(index, Number(event.target.value), initial)}/>
    </label>)}
    <Button onPointerDown={() => {sim.target.current ||= initial; sim.holding.current = true;}}
      onPointerUp={()=>sim.neutral()} onPointerCancel={()=>sim.neutral()} onPointerLeave={()=>sim.neutral()}>
      Hold to apply targets
    </Button>
  </div>;
}
