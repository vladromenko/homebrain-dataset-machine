import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',dataset='ds_35be50d778f44dbb',identifier='ep_20261129T194540_559cf538e1';
const out='outputs/verification/ordinary-retained-review-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const hash=v=>createHash('sha256').update(v).digest('hex');
const report={source:stage.revision,scope:'Actual ordinary recording workspace reviewing an existing native episode; no new controller/recording, movement, STOP or confirmation',blocked:[],errors:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});let page,context;
try{
 context=await browser.newContext({viewport:{width:1440,height:1000}});await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const native=async()=>(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();report.before=await native();assert(!report.before.teleoperation.active&&!report.before.recording.active);
 const original=(await(await context.request.get(`http://127.0.0.1:8020/api/episodes/${dataset}?episode_id=${identifier}`)).json())[0];assert.equal(original.frames.length,58);
 page=await context.newPage();page.setDefaultTimeout(8000);page.on('pageerror',e=>report.errors.push(String(e)));
 await page.route('**/*',async route=>{const q=route.request(),p=new URL(q.url()).pathname,b=q.postDataJSON();
  const inspect=p==='/api/lab/v1/inspect'&&b?.dataset_id===dataset&&b?.episode_id===identifier;
  if(q.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context'].includes(p)&&!inspect){report.blocked.push({path:p,method:q.method()});return route.abort('blockedbyclient');}await route.continue();});
 await page.goto(base+'/lab');report.health=await(await context.request.get(base+'/api/health')).json();assert.equal(report.health.source_commit,stage.revision);assert(report.health.frontend.matches_backend);
 await page.getByRole('button',{name:'Recordings',exact:true}).click();await page.locator('.task-row').filter({hasText:dataset}).getByRole('button',{name:'Browse episodes',exact:true}).click();
 const row=page.locator('.task-row').filter({has:page.getByRole('heading',{name:identifier,exact:true})});
 const saved=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/lab/v1/inspect'&&r.request().method()==='POST');await row.getByRole('button',{name:'Ask about this episode',exact:true}).click();report.selected=await(await saved).json();assert.equal(report.selected.native_ids.dataset_id,dataset);
 await page.keyboard.press('Escape');await reveal();const dialog=await open();report.first=await inspect(dialog,original,0);
 await dialog.getByRole('button',{name:'Play saved frames',exact:true}).click();await page.waitForFunction(()=>Number(document.querySelector('input[type=range]')?.value)>2);
 await dialog.getByRole('button',{name:'Pause saved frames',exact:true}).click();const slider=dialog.getByLabel('Saved Studio frame'),paused=Number(await slider.inputValue());await page.waitForTimeout(150);assert.equal(Number(await slider.inputValue()),paused);
 await slider.focus();await page.keyboard.press('End');report.last=await inspect(dialog,original,57);await dialog.screenshot({path:out+'/ordinary-saved.png'});
 await page.reload();await reveal();const reopened=await open();report.reload=await inspect(reopened,original,0);assert.deepEqual(report.first,report.reload);
 report.after=await native();assert.equal(report.after.hardware_stop_generation,report.before.hardware_stop_generation);assert(!report.after.teleoperation.active&&!report.after.recording.active&&!report.after.teleoperation.hardware_open);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.status='PASS_ACTUAL_ORDINARY_NATIVE_SAVED_REPLAY_AND_RELOAD_NO_HARDWARE_START';
}catch(e){report.error=String(e).split('Call log:')[0];if(page){report.body=await page.locator('main').innerText().catch(()=>null);await page.screenshot({path:out+'/failure.png',fullPage:true}).catch(()=>{});}process.exitCode=1;}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}

async function reveal(){
 await page.getByRole('button',{name:'Robots',exact:true}).click();await page.getByRole('button',{name:'Full recording workspace',exact:true}).click();
}

async function open(){
 await page.getByRole('button',{name:'Review saved frames',exact:true}).click();const dialog=page.getByRole('dialog',{name:'Studio episode · read-only replay',exact:true});
 await dialog.getByLabel('Saved Studio frame').waitFor();await dialog.getByText('Native measured state and actions',{exact:true}).click();return dialog;
}

async function inspect(dialog,record,index){
 await page.waitForFunction(()=>[...document.querySelectorAll('img[alt^="Saved Studio"]')].every(i=>i.complete&&i.naturalWidth>0));
 const frame=record.frames[index],expected=Object.fromEntries(Object.entries(frame).filter(([key])=>key!=='cameras'));assert.deepEqual(JSON.parse(await dialog.locator('pre').innerText()),expected);
 const images=[];for(const role of Object.keys(frame.cameras)){
  const img=dialog.getByAltText('Saved Studio '+role+' camera'),src=await img.getAttribute('src');assert(src.endsWith('/'+frame.cameras[role].path));
  const r=await context.request.get(base+src);assert(r.ok());const sha256=hash(await r.body());assert.equal(sha256,frame.cameras[role].sha256);images.push({role,sha256});
 }
 return {index,source_timestamp_ns:frame.timestamp_ns,state_and_actions_sha256:hash(JSON.stringify(expected)),images};
}
