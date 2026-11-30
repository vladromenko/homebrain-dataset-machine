import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';

export async function startJournalContention(context,runtime,report){
 const e=await(await context.request.get('http://127.0.0.1:8030/api/health')).json();
 const r=await(await context.request.get('http://127.0.0.1:8030/api/lab/rosmaster/status')).json();
 assert(!e.armed&&!e.session.thread_active&&!r.armed&&!r.recording.thread_active,'Preserve existing native owners before a loop-scheduling diagnostic');
 const state={scope:'Injected1.2s rollback-only common SQLite writer lock; real deployed preparation/UI/health; no hardware control',probes:[],events:[]};report.journal_contention=state;
 const helper=fileURLToPath(new URL('./hold-common-journal.py',import.meta.url));
 const child=spawn('/usr/bin/python3',[helper,runtime+'/lab.sqlite','1.2'],{stdio:['ignore','pipe','pipe']});let buffer='',errors='',pending=false;
 child.stdout.on('data',chunk=>{buffer+=chunk.toString();const lines=buffer.split('\n');buffer=lines.pop();for(const line of lines)if(line)state.events.push(JSON.parse(line));});
 child.stderr.on('data',chunk=>errors+=chunk.toString());
 const exited=new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',code=>code===0?resolve():reject(Error('Bounded journal probe failed: '+errors.split('\n')[0])));});
 const deadline=Date.now()+4000;
 while(!state.events.some(row=>row.kind==='locked')&&Date.now()<deadline)await new Promise(resolve=>setTimeout(resolve,10));
 assert(state.events.some(row=>row.kind==='locked'),'Journal lock was not acquired');
 const probe=async()=>{if(pending)return;pending=true;const started_ms=Date.now();try{const response=await context.request.get('http://127.0.0.1:8090/api/health',{timeout:3000});state.probes.push({started_ms,finished_ms:Date.now(),duration_ms:Date.now()-started_ms,status:response.status()});}catch(error){state.probes.push({started_ms,finished_ms:Date.now(),duration_ms:Date.now()-started_ms,error:String(error).split('\n')[0]});}finally{pending=false;}};
 const timer=setInterval(probe,100);
 return async()=>{await exited;clearInterval(timer);while(pending)await new Promise(resolve=>setTimeout(resolve,10));const locked=state.events.find(row=>row.kind==='locked'),released=state.events.find(row=>row.kind==='released');state.completed_while_locked=state.probes.filter(row=>row.status===200&&row.started_ms>locked.wall_ms+75&&row.finished_ms<released.wall_ms).length;state.maximum_health_latency_ms=Math.max(0,...state.probes.map(row=>row.duration_ms));state.journal_rows_changed_by_probe=false;return state;};
}
