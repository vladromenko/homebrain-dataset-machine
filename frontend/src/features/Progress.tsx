import {useEffect,useState} from 'react';
import {api,lab} from '@/lib/api';

export function Progress({project,scope:requested,revision}: {project:string;scope?:string;revision?:number}) {
 const [all,setProgress]=useState<any>(null);
 const [scope,setScope]=useState('motor_development');
 useEffect(()=>{
  const refresh=()=>api(`${lab}/progress?project_id=${encodeURIComponent(project)}`).then(setProgress).catch(()=>setProgress(null));
  refresh();const timer=setInterval(refresh,5000);return ()=>clearInterval(timer);
 },[project,revision]);
 if(!all)return null;
 const scopes=all.source_groups?.scopes;
 const selected=requested||scope;
 const progress=scopes?.[selected]||all;
 const counters=[['Attempts',progress.attempts],['Raw saves',progress.saved_raw],['Technical checks passed',progress.technically_valid],
  ['Admitted motor demonstrations',progress.admitted_motor_demonstrations??0],['Complete evidence histories',progress.admitted_story??0],['Frozen test groups (planned)',progress.frozen_test_groups??0],['Completed test groups',progress.frozen_test_groups_completed??0],['Valid failures',progress.valid_failures],['Assisted',progress.assisted],
  ['Incomplete',progress.incomplete],['Outstanding replacements',progress.source_groups?.outstanding_replacements||0]];
 return <section className="progress-counters" aria-label="Evidence counters">
  {scopes&&!requested&&<label>Collection scope<select value={scope} onChange={event=>setScope(event.target.value)}>
   {Object.keys(scopes).map(name=><option key={name} value={name}>{name.replaceAll('_',' ')}</option>)}</select></label>}
  {counters.map(([label,value])=><div key={label}><strong>{value}</strong><span>{label}</span></div>)}
  <p>{progress.scope.replaceAll('_',' ')}. Planned targets: {Object.values(progress.denominators||{}).join(' · ')}. Raw saves and admitted data are separate.</p>
 </section>;
}
