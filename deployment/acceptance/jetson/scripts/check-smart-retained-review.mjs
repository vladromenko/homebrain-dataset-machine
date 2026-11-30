import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',task='so101-technical-hardware-check',replacement=task+'-attempt-2';
const dataset='ds_7eab44bba4a74b55',identifier='ep_20261129T211401_3b450f8015';
const folder='/home/jetsonnx/Projects/so101_ai_learning/data/'+dataset+'/quarantine/'+identifier;
const out='outputs/verification/smart-retained-review-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const digest=body=>createHash('sha256').update(body).digest('hex');
function fingerprints(){return Object.fromEntries(fs.readdirSync(folder,{recursive:true}).filter(file=>fs.statSync(path.join(folder,file)).isFile()).map(file=>[file,digest(fs.readFileSync(path.join(folder,file)))]));}
const report={source:stage.revision,scope:'Actual Smart Swarm retained technical task to original Studio playback and existing replacement; no controller, recording, motion, STOP, confirmations or new replacement',blocked:[],errors:[],before_files:fingerprints()};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});let page,context;
try{
 context=await browser.newContext({viewport:{width:1440,height:1000}});
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const native=async()=>(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();report.before=await native();assert(!report.before.teleoperation.active&&!report.before.recording.active);
 page=await context.newPage();page.setDefaultTimeout(30000);page.on('pageerror',e=>report.errors.push(String(e)));
 await page.route('**/*',async route=>{const q=route.request(),p=new URL(q.url()).pathname;if(q.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context'].includes(p)){report.blocked.push({path:p,method:q.method()});return route.abort('blockedbyclient');}await route.continue();});
 report.health=await(await context.request.get(base+'/api/health')).json();assert.equal(report.health.source_commit,stage.revision);assert(report.health.frontend.matches_backend);
 const original=(await(await context.request.get(`http://127.0.0.1:8020/api/episodes/${dataset}?episode_id=${identifier}`)).json())[0];assert.equal(original.storage,'quarantine');assert.equal(original.metadata.status,'incomplete');assert.equal(original.metadata.training_demonstration,false);
 await page.goto(base+'/lab?project=smart-swarm&task='+task);await page.getByRole('heading',{name:'SO101 technical hardware check',exact:true,level:1}).waitFor();
 const session=await(await context.request.get(base+'/api/lab/v1/sessions/'+task)).json();assert.equal(session.state,'incomplete');assert.equal(session.native_ids.studio_dataset_id,dataset);assert.equal(session.native_ids.native_episode_id,identifier);
 const dialog=await open();report.first=await inspect(dialog,original,0);
 await dialog.getByRole('button',{name:'Play saved frames',exact:true}).click();await page.waitForFunction(()=>Number(document.querySelector('input[type=range]')?.value)>2);
 await dialog.getByRole('button',{name:'Pause saved frames',exact:true}).click();const slider=dialog.getByLabel('Saved Studio frame'),paused=Number(await slider.inputValue());await page.waitForTimeout(200);assert.equal(Number(await slider.inputValue()),paused);
 await slider.focus();await page.keyboard.press('End');assert.equal(Number(await slider.inputValue()),original.frames.length-1);report.last=await inspect(dialog,original,original.frames.length-1);
 await dialog.getByText(/Excluded from training/).waitFor();await dialog.screenshot({path:out+'/smart-saved.png'});
 await page.reload();const reopened=await open();report.reload=await inspect(reopened,original,0);assert.deepEqual(report.first,report.reload);await page.keyboard.press('Escape');
 await page.getByRole('button',{name:'Open replacement attempt',exact:true}).click();await page.waitForFunction(id=>localStorage.getItem('homebrain-session')===id,replacement);
 assert.equal(await page.getByRole('button',{name:'Review saved frames',exact:true}).count(),0);await page.getByRole('button',{name:'Start control',exact:true}).waitFor();
 report.replacement=await(await context.request.get(base+'/api/lab/v1/sessions/'+replacement)).json();assert.equal(report.replacement.state,'prepared');assert.notEqual(report.replacement.native_ids.studio_dataset_id,dataset);assert(!report.replacement.native_ids.native_episode_id);
 report.after=await native();assert.equal(report.after.hardware_stop_generation,report.before.hardware_stop_generation);assert(!report.after.teleoperation.active&&!report.after.recording.active&&!report.after.teleoperation.hardware_open);
 report.after_files=fingerprints();assert.deepEqual(report.before_files,report.after_files);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.frames=original.frames.length;report.original_files_unchanged=Object.keys(report.before_files).length;report.status='PASS_ACTUAL_SMART_RETAINED_NATIVE_REPLAY_RELOAD_AND_SEPARATE_PREPARED_REPLACEMENT_NO_HARDWARE_START';
}catch(e){report.error=String(e).split('Call log:')[0];if(page){report.body=await page.locator('main').innerText().catch(()=>null);await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});}process.exitCode=1;}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}

async function open(){
 await page.getByRole('button',{name:'Review saved frames',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Studio episode · read-only replay',exact:true});await dialog.getByLabel('Saved Studio frame').waitFor();await dialog.getByText('Native measured state and actions',{exact:true}).click();return dialog;
}

async function inspect(dialog,record,index){
 await page.waitForFunction(()=>[...document.querySelectorAll('img[alt^="Saved Studio"]')].every(i=>i.complete&&i.naturalWidth>0));
 const frame=record.frames[index],expected=Object.fromEntries(Object.entries(frame).filter(([key])=>key!=='cameras'));
 assert.deepEqual(JSON.parse(await dialog.locator('pre').innerText()),expected);const images=[];
 for(const role of Object.keys(frame.cameras)){
  const img=dialog.getByAltText('Saved Studio '+role+' camera'),src=await img.getAttribute('src');assert(src.endsWith('/'+frame.cameras[role].path));
  const response=await context.request.get(base+src);assert(response.ok());const sha256=digest(await response.body());assert.equal(sha256,frame.cameras[role].sha256);images.push({role,sha256,...await img.evaluate(i=>({width:i.naturalWidth,height:i.naturalHeight}))});
 }
 return {index,source_timestamp_ns:frame.timestamp_ns,state_and_actions_sha256:digest(JSON.stringify(expected)),images};
}
