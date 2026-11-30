import {useState} from 'react';
import {api,lab} from '@/lib/api';
import {Button} from '@/components/ui/button';

export function TankPreview() {
 const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
 async function connect() {
  setBusy(true);setMessage('Connecting Tank camera…');
  try{
   const preview=await api(`${lab}/tank/preview`,{});
   setMessage(preview.connected===true?'Tank camera source connected. Live view shows native frame freshness.':
    'Tank camera preview requested. Live view shows native frame freshness.');
  }catch(error){setMessage(String(error));}
  finally{setBusy(false);}
 }
 return <div className="camera-view-tabs"><Button variant="outline" disabled={busy} onClick={connect}>Connect Tank camera</Button>
  {message&&<span role="status">{message}</span>}</div>;
}
