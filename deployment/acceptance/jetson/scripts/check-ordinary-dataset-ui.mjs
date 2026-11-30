import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {startJournalContention} from './journal-contention.mjs';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const base='http://127.0.0.1:8090',native='http://127.0.0.1:8020';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json'));
const cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const out='outputs/verification/ordinary-dataset-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={source:stage.revision,scope:'Actual deployed existing dataset preparation and reload only; no control or writer Start',requests:[],blocked:[],errors:[],frames:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
let finishContention;
try{
 const context=await browser.newContext({viewport:{width:1440,height:1000}});
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const before=await(await context.request.get(native+'/api/lab/status')).json();assert(!before.teleoperation.active&&!before.recording.active&&before.preview.active);
 const catalog=await(await context.request.get(base+'/api/lab/v1/so101/datasets')).json();
 const chosen=catalog.datasets.find(row=>row.dataset_id==='ds_8ba060b36e1440fe'&&row.camera_mode==='wrist_only');assert(chosen,'No actual existing wrist dataset available');report.chosen=chosen;
 const originals=evidenceFiles('/home/jetsonnx/Projects/so101_ai_learning/data/'+chosen.dataset_id);
 const hashes=Object.fromEntries(originals.map(path=>[path,createHash('sha256').update(fs.readFileSync(path)).digest('hex')]));
 const page=await context.newPage();
 await page.route('**/*',async route=>{
  const request=route.request(),path=new URL(request.url()).pathname,body=request.postDataJSON();
  const allowed=request.method()==='GET'||['/api/lab/v1/select','/api/lab/v1/view-context'].includes(path)||
   path==='/api/lab/v1/actions'&&body?.action==='prepare_session'&&body?.arguments?.dataset_choice?.dataset_id===chosen.dataset_id;
  if(!allowed){report.blocked.push({path,method:request.method(),action:body?.action});await route.abort('blockedbyclient');return;}
  report.requests.push({path,method:request.method(),action:body?.action});await route.continue();
 });
 page.on('pageerror',e=>report.errors.push(String(e)));
 page.on('response',response=>{if(response.url().includes('/api/lab/v1/frame/so101/wrist'))report.frames.push({status:response.status(),age_ms:response.headers()['x-frame-age-ms'],sequence:response.headers()['x-frame-sequence']});});
 await page.goto(base+'/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Record',exact:true}).click();
 await page.getByRole('button',{name:'Full recording workspace',exact:true}).click();
 await page.getByRole('heading',{level:1,name:'Place a cube in the marked box',exact:true}).waitFor();
 await page.getByLabel('Recording dataset',{exact:true}).selectOption(chosen.dataset_id);
 if(process.env.HOMEBRAIN_TEST_WRONG_MODE==='1'){
  await page.getByLabel('SO101 input mode',{exact:true}).selectOption('manual');
  const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/lab/v1/actions')&&r.request().postDataJSON()?.action==='prepare_session'),page.getByRole('button',{name:'Prepare session',exact:true}).click()]);
  let result=await response.json();const operationId=result.operation_id,until=Date.now()+20000;
  while(result.status==='pending'&&Date.now()<until){await page.waitForTimeout(100);result=await(await context.request.get(base+'/api/lab/v1/operations/'+operationId)).json();}
  assert.equal(result.status,'rejected');assert(result.message.includes('Preserve this existing native protocol with Physical leader'));
  await page.waitForTimeout(700);const body=await page.locator('body').innerText(),status=await(await context.request.get(native+'/api/lab/status')).json();
  report.wrong_mode={terminal:result,error_visible:body.includes(result.message),native_idle:!status.teleoperation.active&&!status.recording.active&&!status.teleoperation.hardware_open,stop_generation:status.hardware_stop_generation};
  assert(report.wrong_mode.native_idle);assert.equal(status.hardware_stop_generation,before.hardware_stop_generation);
  assert.deepEqual(Object.fromEntries(originals.map(path=>[path,createHash('sha256').update(fs.readFileSync(path)).digest('hex')])),hashes);report.wrong_mode.original_files_unchanged=originals.length;
  assert(report.wrong_mode.error_visible,'Authoritative native protocol rejection was lost after the pending HTTP acknowledgement');
 }
 await page.getByLabel('SO101 input mode',{exact:true}).selectOption('leader');
 if(process.env.HOMEBRAIN_TEST_JOURNAL_CONTENTION==='1')finishContention=await startJournalContention(context,cfg.runtime,report);
 await page.getByRole('button',{name:'Prepare session',exact:true}).click();
 await page.getByRole('button',{name:'Enable control',exact:true}).waitFor();
 const identifier=await page.evaluate(()=>localStorage.getItem('homebrain-session'));assert(identifier);
 const selected=await(await context.request.get(base+'/api/lab/v1/sessions/'+identifier)).json();
 assert.equal(selected.project_state.input_mode,'leader');assert.equal(selected.native_ids.dataset_id,chosen.dataset_id);assert.deepEqual(selected.project_state.recording_dataset.cameras,['wrist']);
 report.prepared={session_id:identifier,input_mode:selected.project_state.input_mode,state:selected.state,native_ids:selected.native_ids,dataset:selected.project_state.recording_dataset};
 await page.reload();await page.getByRole('button',{name:'Full recording workspace',exact:true}).click();await page.getByRole('heading',{level:1,name:'Place a cube in the marked box',exact:true}).waitFor();
 await page.getByLabel('Recording dataset',{exact:true}).waitFor();
 assert.equal(await page.getByLabel('Recording dataset',{exact:true}).inputValue(),chosen.dataset_id);
 assert(await page.getByLabel('Recording dataset',{exact:true}).isDisabled());
 await page.getByRole('img',{name:'so101 wrist',exact:true}).waitFor();await page.waitForTimeout(1200);
 report.rendered_wrist=await page.getByRole('img',{name:'so101 wrist',exact:true}).evaluate(img=>({width:img.naturalWidth,height:img.naturalHeight}));assert.equal(report.rendered_wrist.width,640);
 report.body=await page.locator('main').innerText();await page.screenshot({path:out+'/prepared-and-reloaded.png',fullPage:true});
 const after=await(await context.request.get(native+'/api/lab/status')).json();
 assert.equal(after.hardware_stop_generation,before.hardware_stop_generation);assert(!after.teleoperation.active&&!after.recording.active);
 report.native_unchanged={stop_generation:after.hardware_stop_generation,controller_active:false,recording_active:false};
 assert.deepEqual(Object.fromEntries(originals.map(path=>[path,createHash('sha256').update(fs.readFileSync(path)).digest('hex')])),hashes);report.original_files_unchanged=originals.length;
 if(finishContention){await finishContention();finishContention=null;assert(report.journal_contention.completed_while_locked>=2,'Synchronous journal intent blocked the common server event loop');}
 report.status='PASS_EXISTING_NATIVE_DATASET_PREPARED_AND_REOPENED_NO_HARDWARE_START';
}catch(error){report.error=String(error);try{const pages=browser.contexts().flatMap(c=>c.pages());report.failure_body=await pages[0]?.locator('main').innerText();}catch{}process.exitCode=1;}
finally{if(finishContention)await finishContention().catch(error=>report.contention_cleanup_error=String(error).split('\n')[0]);fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,blocked:report.blocked,report:out+'/report.json'}));await browser.close();}

function evidenceFiles(root){
 return fs.readdirSync(root,{withFileTypes:true}).flatMap(entry=>{const path=root+'/'+entry.name;
  return entry.isDirectory()?evidenceFiles(path):/^(dataset|episode)\.json$|^frames\.jsonl$/.test(entry.name)?[path]:[];});
}
