import {useEffect,useState} from 'react';
import {api} from '@/lib/api';

export function BuildStatus() {
 const [status,setStatus]=useState<any>(null);
 const [mismatch,setMismatch]=useState(false);
 useEffect(()=>{
  Promise.all([api('/api/health'),api('/lab-assets/build.json')]).then(([backend,frontend])=>{
   const executing = new URL(import.meta.url).pathname.replace('/lab-assets/','');
   setStatus(backend);setMismatch(!backend.frontend?.matches_backend || frontend.frontend_hash!==backend.frontend?.frontend_hash || !frontend.assets?.[executing]);
  }).catch(()=>setMismatch(true));
 },[]);
 return <div className={mismatch?'notice error build-status':'build-status'} role={mismatch?'alert':undefined}>
  {mismatch?'Application versions do not match. Reload this tab; if this remains, redeploy the matching operator build.':
   `Homebrain Lab · app ${status?.source_commit?.slice(0,7)||'checking'} · UI ${status?.frontend?.frontend_hash?.slice(0,10)||'checking'}`}
 </div>;
}
