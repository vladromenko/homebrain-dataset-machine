import {useState} from 'react';
import {api,lab} from '@/lib/api';
import {Button} from '@/components/ui/button';

export function StudioPreview({recording=false}:{recording?:boolean}) {
 const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
 async function connect() {
  setBusy(true);setMessage('Connecting cameras…');
  try{
   const preview=await api(`${lab}/so101/preview`,{});
   setMessage(preview.active?'Cameras connected. Live views show current frame freshness.':'Studio camera connection is pending.');
  }catch(error){setMessage(String(error));}
  finally{setBusy(false);}
 }
 return <div className="camera-view-tabs"><Button variant="outline" disabled={busy||recording} onClick={connect}>Connect SO101 cameras</Button>
  {message&&<span role="status">{message}</span>}</div>;
}
