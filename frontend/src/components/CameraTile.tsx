import { useEffect, useRef, useState } from 'react';
import { Expand, Square, VideoOff } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from './ui/dialog';
import { api, lab } from '@/lib/api';
import {rememberViewFrame,selectCamera} from '@/lib/viewFrames';

export function CameraTile({robot, role, recordingState, refreshMs = 1000}: {robot: string; role: string; recordingState: string; refreshMs?: number}) {
  const frame = useNativeFrame(robot, role, refreshMs);
  const [focused, setFocused] = useState(false);
  const label = role === 'top' ? 'Workspace · top' : role === 'wrist' ? 'Gripper · wrist' : 'Robot · front';
  return <section className="camera-tile">
    <div className="camera-head"><span>{label}</span><Badge variant="outline">{robot.toUpperCase()} · {frame.failed ? 'OFFLINE' : frame.age!==null&&frame.age>500?'OLDER FRAME':'LIVE'}</Badge>
      <Button variant="ghost" size="icon" aria-label={`Focus ${robot} ${role} camera`}
        onClick={() => {selectCamera(robot,role);setFocused(true);}}><Expand size={14}/></Button>
    </div><CameraImage {...frame} label={`${robot} ${role}`}/>
    <footer><span className={frame.failed ? 'status-dot warning' : 'status-dot'}/>
      {frame.failed ? 'Unavailable / stale' : 'Native shared view'}<span>{frame.age === null ? 'Age unavailable' : `${Math.round(frame.age)} ms`}</span>
    </footer>
    <Dialog open={focused} onOpenChange={setFocused}><DialogContent className="camera-focus-dialog">
      <DialogHeader><DialogTitle>{robot.toUpperCase()} · {label} · {recordingState.replaceAll('_', ' ')}</DialogTitle></DialogHeader>
      <Button variant="destructive" onClick={() => api(`${lab}/stop/${robot}`, {})}><Square size={13}/> STOP {robot.toUpperCase()}</Button>
      <CameraImage {...frame} label={`${robot} ${role}`}/>
      <p className="muted">Native source pixels · {frame.age === null ? 'age unavailable' : `${Math.round(frame.age)} ms estimated age`} · {recordingState}</p>
    </DialogContent></Dialog>
  </section>;
}

function useNativeFrame(robot: string, role: string, refreshMs: number) {
  const [source, setSource] = useState('');
  const [received, setReceived] = useState<{age:number;at:number}|null>(null);
  const age=useFrameAge(received);
  const [failed, setFailed] = useState(true);
  const current = useRef('');
  useEffect(() => {
    let active = true, pending = false;
    const refresh = async () => {
      if (document.hidden || pending) return;
      pending = true;
      try {
        const started=performance.now();
        const response = await fetch(`${lab}/frame/${robot}/${role}`, {credentials: 'same-origin',signal:AbortSignal.timeout(2000)});
        if (!response.ok) throw new Error('Native frame unavailable');
        const blob = await response.blob();
        if (active) {
          rememberViewFrame(robot,role,response.headers.get('X-Frame-Ref'));
          const next = URL.createObjectURL(blob);
          if (current.current) URL.revokeObjectURL(current.current);
          current.current = next; setSource(next);
          const age = response.headers.get('X-Frame-Age-Ms');
          setReceived(age !== null && Number.isFinite(Number(age)) ? {age:Number(age)+performance.now()-started,at:performance.now()} : null); setFailed(false);
        }
      } catch { if (active) setFailed(true); }
      finally { pending = false; }
    };
    refresh(); const timer = setInterval(refresh, Math.max(200, refreshMs));
    return () => {active = false; clearInterval(timer); if (current.current) URL.revokeObjectURL(current.current);};
  }, [robot, role, refreshMs]);
  return {source, age, failed:failed||age!==null&&age>Math.max(1500,refreshMs*3)};
}

function useFrameAge(received:{age:number;at:number}|null) {
 const [now,setNow]=useState(performance.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(performance.now()),250);return()=>clearInterval(timer);},[]);
 return received?received.age+Math.max(0,now-received.at):null;
}

function CameraImage({source, failed, label}: {source: string; failed: boolean; label: string}) {
  return <div className="camera-image">{source && <img src={source} alt={label}/>}
    {failed && <div className="camera-unavailable"><VideoOff size={23}/><span>View unavailable</span>
      <small>Native source disconnected or stale. Check its connection.</small></div>}
  </div>;
}
