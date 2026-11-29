import {useEffect,useState} from 'react';
import {api} from '@/lib/api';
import {Button} from '@/components/ui/button';

export function BuildStatus() {
 const [status,setStatus]=useState<any>(null);
 const [mismatch,setMismatch]=useState(false);
 useEffect(()=>{
  let active=true;
  const check=()=>Promise.all([api('/api/health'),api('/lab-assets/build.json')]).then(([backend,frontend])=>{
   if(!active)return;
   const executing = new URL(import.meta.url).pathname.replace('/lab-assets/','');
   setStatus(backend);setMismatch(!backend.frontend?.matches_backend || frontend.frontend_hash!==backend.frontend?.frontend_hash || !frontend.assets?.[executing]);
  }).catch(()=>{if(active)setMismatch(true);});
  check();const timer=setInterval(check,10000);
  return()=>{active=false;clearInterval(timer);};
 },[]);
 return <div className={mismatch?'notice error build-status':'build-status'} role={mismatch?'alert':undefined}>
  {mismatch?<><span>Homebrain was updated or its build is unavailable. Finish or stop the current operation, then reload this workspace.</span>
   <Button variant="outline" size="sm" onClick={()=>location.reload()}>Reload workspace</Button></>:
   `Homebrain Lab · app ${status?.source_commit?.slice(0,7)||'checking'} · UI ${status?.frontend?.frontend_hash?.slice(0,10)||'checking'}`}
 </div>;
}
