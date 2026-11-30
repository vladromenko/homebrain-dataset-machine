import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',out='outputs/verification/studio-saved-ui-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});let dataset;
const report={source:stage.revision,scope:'Actual common read-only review of original native Studio hardware episodes; no new recording or physical motion',blocked:[],errors:[],cases:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});let page,context;
try{
 context=await browser.newContext({viewport:{width:1440,height:1000}});
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const native=async()=>(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();report.before=await native();assert(!report.before.teleoperation.active&&!report.before.recording.active);
 page=await context.newPage();page.setDefaultTimeout(30000);page.on('pageerror',e=>report.errors.push(String(e)));
 await page.route('**/*',async route=>{const q=route.request(),path=new URL(q.url()).pathname;if(q.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context'].includes(path)){report.blocked.push({path,method:q.method()});return route.abort('blockedbyclient');}await route.continue();});
 await page.goto(base+'/lab');report.health=await(await context.request.get(base+'/api/health')).json();assert.equal(report.health.source_commit,stage.revision);assert(report.health.frontend.matches_backend);
 for(const [selected,identifier] of (process.env.HOMEBRAIN_TEST_STUDIO_LEGACY_ONLY==='1'?[['ds_8ba060b36e1440fe','ep_20261112T003649_156b255a7a']]:[['ds_35be50d778f44dbb','ep_20261129T194540_559cf538e1'],['ds_35be50d778f44dbb','ep_20261129T194325_19e4965676'],['ds_7eab44bba4a74b55','ep_20261129T211401_3b450f8015']])){dataset=selected;
  const original=(await(await context.request.get(`http://127.0.0.1:8020/api/episodes/${dataset}?episode_id=${identifier}`)).json())[0];assert(original.frames.length>3);
  const dialog=await open(identifier);const first=await inspect(dialog,original,0,identifier+'-first');
  await dialog.getByRole('button',{name:'Play saved frames',exact:true}).click();
  await page.waitForFunction(()=>Number(document.querySelector('input[type=range]')?.value)>2);
  await dialog.getByRole('button',{name:'Pause saved frames',exact:true}).click();const slider=dialog.getByLabel('Saved Studio frame'),paused=Number(await slider.inputValue());await page.waitForTimeout(200);assert.equal(Number(await slider.inputValue()),paused);
  await slider.focus();await page.keyboard.press('End');assert.equal(Number(await slider.inputValue()),original.frames.length-1);const last=await inspect(dialog,original,original.frames.length-1,identifier+'-last');
  if(original.storage==='quarantine')await dialog.getByText(/Excluded from training/).waitFor();
  await dialog.screenshot({path:out+'/'+identifier+'.png'});
  await page.reload();const reopened=await open(identifier);const afterReload=await inspect(reopened,original,0,identifier+'-reload');assert.deepEqual(first.state,afterReload.state);
  report.cases.push({dataset,identifier,storage:original.storage,native_status:original.metadata.status,frames:original.frames.length,recording_actor:original.metadata.recording_actor,training_demonstration:original.metadata.training_demonstration,first,last,paused_frame:paused,reopened_after_reload:true});
  await page.reload();
 }
 report.after=await native();assert.equal(report.after.hardware_stop_generation,report.before.hardware_stop_generation);assert(!report.after.teleoperation.active&&!report.after.recording.active&&!report.after.teleoperation.hardware_open);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.status='PASS_ACTUAL_COMMON_NATIVE_STUDIO_SAVED_PNG_STATE_ACTION_REPLAY_AND_RELOAD';
}catch(e){report.error=String(e);if(page){report.body=await page.locator('main').innerText().catch(()=>null);await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});}process.exitCode=1;}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}

async function open(identifier){
 await page.getByRole('button',{name:'Recordings',exact:true}).click();
 const card=page.locator('.task-row').filter({hasText:dataset});await card.getByRole('button',{name:'Browse episodes',exact:true}).click();
 const row=page.locator('.task-row').filter({has:page.getByRole('heading',{name:identifier,exact:true})});await row.getByRole('button',{name:'Review saved frames',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Studio episode · read-only replay',exact:true});await dialog.getByLabel('Saved Studio frame').waitFor();await dialog.getByText('Native measured state and actions',{exact:true}).click();return dialog;
}

async function inspect(dialog,record,index,label){
 await page.waitForFunction(()=>[...document.querySelectorAll('img[alt^="Saved Studio"]')].every(img=>img.complete&&img.naturalWidth>0));
 const value=JSON.parse(await dialog.locator('pre').innerText()),expected=Object.fromEntries(Object.entries(record.frames[index]).filter(([key])=>key!=='cameras'));assert.deepEqual(value,expected);
 const images=[];
 for(const role of Object.keys(record.frames[index].cameras)){
  const img=dialog.getByAltText('Saved Studio '+role+' camera'),src=await img.getAttribute('src');assert(src.endsWith('/'+record.frames[index].cameras[role].path));
  const response=await context.request.get(base+src);assert(response.ok());const body=await response.body(),sha256=createHash('sha256').update(body).digest('hex');assert.equal(sha256,record.frames[index].cameras[role].sha256);fs.writeFileSync(out+'/'+label+'-'+role+'.png',body);images.push({role,sha256,...await img.evaluate(i=>({width:i.naturalWidth,height:i.naturalHeight}))});
 }
 return {index,source_timestamp_ns:value.timestamp_ns,state:value['observation.state'],action:value.action,applied_raw_ticks:value.action_raw_ticks,images};
}
