import {useEffect,useState} from 'react';
import {Button} from '@/components/ui/button';
import {Card} from '@/components/ui/card';
import {api,lab} from '@/lib/api';

export function DevicePairing() {
 const [pair,setPair]=useState<any>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[now,setNow]=useState(Date.now());
 useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer);},[]);
 async function create() {
  setBusy(true);setError('');
  try{const result=await api(`${lab}/auth/pairing`,{});setPair({...result,expires:Date.now()+result.expires_in_s*1000});}
  catch(failure){setError(String(failure));}finally{setBusy(false);}
 }
 return <Card className="settings-card"><h2>Pair a phone or tablet</h2>
  <p>Open the trusted local address on the other device, then enter the one-use code there.</p>
  <Button variant="outline" disabled={busy} onClick={create}>{busy?'Preparing code…':'Create pairing code'}</Button>
  {pair&&<div className="device-pairing"><a href={pair.url} target="_blank" rel="noreferrer">{pair.url}</a>
   <label>One-use pairing code<output className="pairing-code">{pair.code}</output></label>
   <p role="status">{now<pair.expires?`Expires in ${Math.ceil((pair.expires-now)/1000)} seconds.`:'Code expired. Create another code to pair.'}</p></div>}
  {error&&<p role="alert">{error}</p>}
 </Card>;
}
