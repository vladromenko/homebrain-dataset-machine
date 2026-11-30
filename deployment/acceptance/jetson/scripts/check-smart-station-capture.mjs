import fs from 'node:fs';
import assert from 'node:assert/strict';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',out='outputs/verification/smart-station-camera-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={source:stage.revision,scope:'Actual Smart Swarm Capture station views; existing native camera-only preview, no control/record/confirmation',blocked:[],errors:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
let page;
try{
 const context=await browser.newContext({viewport:{width:1440,height:1000}});
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const native=async()=>(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();
 report.before=await native();assert(!report.before.teleoperation.active&&!report.before.recording.active);
 page=await context.newPage();page.setDefaultTimeout(30000);page.on('pageerror',e=>report.errors.push(String(e)));report.actions=[];
 await page.route('**/*',async route=>{const q=route.request(),path=new URL(q.url()).pathname,b=q.postDataJSON();
  const action=path==='/api/lab/v1/actions'&&b?.project_id==='smart-swarm'&&b?.target_id==='station-setup'&&['capture_station','readiness'].includes(b?.action);if(path==='/api/lab/v1/actions')report.actions.push({action:b?.action,at_ms:Date.now()});
  if(q.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context'].includes(path)&&!action){report.blocked.push({path,action:b?.action});return route.abort('blockedbyclient');}await route.continue();});
 await page.goto(base+'/lab?project=smart-swarm&task=station-setup');
 await page.getByText('Other available project steps',{exact:true}).waitFor();
 await page.waitForFunction(()=>document.querySelector('.project-actions button:not([disabled])'),{},{timeout:60000});
 await page.getByText('Other available project steps',{exact:true}).click();
 await page.getByLabel('Available project step').selectOption('capture_station');
 await page.waitForFunction(()=>[...document.querySelectorAll('.project-actions button')].some(b=>b.textContent==='Capture current station views'&&!b.disabled),{},{timeout:30000});
 const [response]=await Promise.all([page.waitForResponse(r=>r.request().method()==='POST'&&r.url().endsWith('/api/lab/v1/actions')&&r.request().postDataJSON()?.action==='capture_station'),page.getByRole('button',{name:'Capture current station views',exact:true}).click()]);
 report.action=await response.json();
 report.initial_action=report.action;const until=Date.now()+90000;
 while(report.action.status==='pending'&&Date.now()<until){await page.waitForTimeout(500);const session=await(await context.request.get(base+'/api/lab/v1/sessions/station-setup')).json();const row=session.project_state?.homebrain_operations?.find(row=>row.operation_id===report.initial_action.operation_id);if(row)report.action=row;}
 report.references=await(await context.request.get(base+'/api/lab/v1/setup-views')).json();
 report.after=await native();assert.equal(report.after.hardware_stop_generation,report.before.hardware_stop_generation);assert(!report.after.teleoperation.active&&!report.after.recording.active&&!report.after.teleoperation.hardware_open);
 report.body=await page.locator('main').innerText();await page.screenshot({path:out+'/station.png',fullPage:true});
 fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));
 assert.equal(report.action.status,'accepted',report.action.message);assert(report.after.preview.active&&report.after.preview.camera_only&&!report.after.preview.torque_enabled);
 assert(report.references.current_boot);for(const role of ['top','wrist']){const view=report.references.views.find(v=>v.robot_id==='so101'&&v.role===role);assert(view);const response=await context.request.get(base+view.url);assert(response.ok());fs.writeFileSync(out+'/'+role+'.jpg',await response.body());}
 assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.status='PASS_ACTUAL_SMART_NATIVE_CAMERA_ONLY_START_CAPTURE_NO_MOTION_OR_CONFIRMATION';
}catch(e){report.error=String(e);if(page){report.body=await page.locator('main').innerText().catch(()=>null);await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});}process.exitCode=1;}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,action:report.action?.status,report:out+'/report.json'}));await browser.close();}
