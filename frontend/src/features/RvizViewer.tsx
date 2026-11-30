import {useEffect,useState} from 'react';
import {Button} from '@/components/ui/button';
import {Dialog,DialogContent,DialogHeader,DialogTitle} from '@/components/ui/dialog';
import {api,lab} from '@/lib/api';

export function RvizViewer({robot='tank',captureId}:{robot?:string,captureId?:string}) {
  const [open,setOpen]=useState(false),[state,setState]=useState<any>(null),[error,setError]=useState('');
  async function begin() {
    setOpen(true);setError('');setState({state:'starting'});
    try {setState(await api(`${lab}/rviz`,{robot_id:robot,capture_id:captureId||null}));}
    catch(error){setError(String(error));}
  }
  async function close() {
    setOpen(false);
    try {await api(`${lab}/rviz/close`,{});} catch(error){setError(String(error));}
  }
  useEffect(()=>{
    if(!open)return;
    let active=true;
    const timer=setInterval(()=>api(`${lab}/rviz`).then(value=>{if(active)setState(value);}).catch(error=>{if(active)setError(String(error));}),1500);
    return ()=>{active=false;clearInterval(timer);};
  },[open]);
  return <><Button variant="outline" disabled={robot==='so101'} onClick={begin}>{captureId?'Open MCAP in RViz':'Open RViz'}</Button>
    {robot==='so101'&&<p className="muted">SO101 has no native ROS sensor producer. Its live cameras remain available in Control.</p>}
    {error&&!open&&<p role="alert">{error}</p>}
    <Dialog open={open} onOpenChange={value=>{if(!value)close();}}><DialogContent className="replay-dialog">
      <DialogHeader><DialogTitle>{captureId?'REPLAY':'LIVE'} · {robot.toUpperCase()} · native RViz</DialogTitle></DialogHeader>
      <p>Observation only. Orbit, pan and zoom in RViz. Robot controls remain in Homebrain.</p>
      <p className="muted">Native robot frames are unregistered to the room and each other. Unavailable streams remain unavailable; no map is assumed.</p>
      {error?<div><p role="alert">{error}</p><Button onClick={begin}>Retry RViz</Button></div>:state?.state==='running'?<iframe src="/lab/rviz/" title="Native RViz sensor viewer" style={{width:'100%',height:'66vh',minHeight:320,border:0}}/>:
        <p role="status">{state?.state==='failed'||state?.state==='interrupted'||state?.state==='closed'?state.message||state.reason:'Starting native RViz…'}</p>}
      <Button variant="outline" onClick={close}>Close RViz</Button>
    </DialogContent></Dialog></>;
}
