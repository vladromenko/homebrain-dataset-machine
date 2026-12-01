import { lazy, Suspense, useEffect, useState } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { api, lab } from '@/lib/api';
import {RvizViewer} from './RvizViewer';
import {CaptureQuality} from './CaptureQuality';
const WebViewer = lazy(() => import('@rerun-io/web-viewer-react'));

export function ReplayCatalog() {
  const [records, setRecords] = useState<any[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    const refresh = () => api(`${lab}/replays`).then(value => setRecords(value.captures)).catch(() => {});
    refresh(); const timer = setInterval(refresh, 4000);
    window.addEventListener('homebrain-capture-changed', refresh);
    return () => {clearInterval(timer); window.removeEventListener('homebrain-capture-changed', refresh);};
  }, []);
  return <>
    <div className="list-heading"><h2>Sensor archives & 3D replay</h2><span>Native MCAP · observation evidence</span></div>
    <div className="task-list">{records.map(record => <Card className="task-row" key={record.id}>
      <div><h3>{record.domain||'REAL'} · {record.kind}</h3><p>{record.id} · {record.requested_seconds} s · {record.phase}</p>
        <p>Diagnostic evidence · training ineligible · native coordinate frames</p><CaptureQuality quality={record.quality} phase={record.phase}/></div>
      {record.domain!=='SIM'&&<Button variant="outline" disabled={record.phase !== 'complete'} onClick={() => setSelected(record.id)}>Open replay</Button>}
      {record.phase==='complete'&&<SavedRviz record={record}/>}
    </Card>)}</div>
    <Dialog open={!!selected} onOpenChange={value => {if (!value) setSelected(null);}}>
      <DialogContent className="replay-dialog"><DialogHeader><DialogTitle>Native sensor replay</DialogTitle></DialogHeader>
        {selected && <Replay identifier={selected}/>}
      </DialogContent>
    </Dialog>
  </>;
}

function SavedRviz({record}:any) {
  const [robot,setRobot]=useState(record.simulation?.robots?.[0]||'tank');
  return <div>{record.domain==='SIM'&&<label>Robot<select aria-label="MCAP replay robot" value={robot} onChange={event=>setRobot(event.target.value)}>
    {(record.simulation?.robots||[]).map((name:string)=><option key={name} value={name}>{name.toUpperCase()}</option>)}
  </select></label>}<RvizViewer robot={robot} captureId={record.id} simulationReplay={record.domain==='SIM'}/></div>;
}

function Replay({identifier}: {identifier: string}) {
  const [state, setState] = useState<any>({state: 'pending'});
  const [url, setUrl] = useState('');
  useEffect(() => {
    let active = true, blob = '', pending = false, accepted=false;
    const fail=(error:unknown)=>{accepted=false;if(active)setState({state:'failed',message:String(error)});};
    const apply=async(value:any)=>{
      if(!active)return;
      setState(value);
      if(value.state==='failed')accepted=false;
      if(value.state==='ready'&&!blob){
        accepted=false;const response=await fetch(value.url,{credentials:'same-origin'});
        if(!response.ok)throw new Error('Native derived view unavailable');
        const data=await response.blob();if(active){blob=URL.createObjectURL(data);setUrl(blob);}
      }
    };
    api(`${lab}/replays/${identifier}`, {}).then(value=>{
      if(!active)return;
      if(!['pending','ready'].includes(value.state))throw new Error(value.message||'Replay preparation was not accepted');
      accepted=true;return apply(value);
    }).catch(fail);
    const timer = setInterval(async () => {
      if (!accepted||pending) return;
      pending = true;
      try {
        const value = await api(`${lab}/replays/${identifier}`);
        if(!['pending','ready','failed'].includes(value.state))throw new Error('Accepted replay job is unavailable; reopen it explicitly to retry.');
        await apply(value);
      } catch (error) {fail(error);}
      finally {pending = false;}
    }, 1500);
    return () => {active = false; clearInterval(timer); if (blob) URL.revokeObjectURL(blob);};
  }, [identifier]);
  return <div><p className="muted">Derived local view of the original MCAP. Native names and clocks are retained; unknown transforms remain unknown.</p>
    {url ? <Suspense fallback={<p>Loading local viewer…</p>}>
      <WebViewer width="100%" height="62vh" rrd={url} analytics="off" hideWelcomeScreen memoryLimit="512MB"/>
    </Suspense> : <div className="viewer-loading">{state.state === 'failed' ? state.message : 'Preparing synchronized local replay…'}</div>}
  </div>;
}
