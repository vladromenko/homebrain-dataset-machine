import fs from 'node:fs';
import assert from 'node:assert/strict';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',episode=process.env.HOMEBRAIN_EPISODE_ID||'06228543be864a85a78f4ee69664624a';
const out='outputs/verification/sim-replay-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={source:stage.revision,episode,capture_evidence:process.env.HOMEBRAIN_CAPTURE_EVIDENCE||'verification/sim-recording-2026-11-29T22-46-17.131Z/report.json',scope:'Actual deployed catalog/video controls and state/action replay after reload; capture/movement were separately measured on the same revision',errors:[],blocked:[],videos:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});const context=await browser.newContext({viewport:{width:1280,height:1000}});let page;
try {
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const receipt=await context.request.get(base+'/api/lab/v1/explorer-episodes/'+episode);assert(receipt.ok());report.receipt=await receipt.json();
 page=await context.newPage();page.setDefaultTimeout(30000);
 await page.route('**/*',async route=>{const request=route.request(),path=new URL(request.url()).pathname;if(request.method()!=='GET'&&!['/api/lab/v1/view-context'].includes(path)){report.blocked.push({path,method:request.method()});return route.abort('blockedbyclient');}await route.continue();});
 page.on('pageerror',error=>report.errors.push(String(error)));report.native_before=await physical();
 await page.goto(base+'/lab');await page.getByRole('button',{name:'Recordings',exact:true}).click();
 await openReplay();await page.getByRole('button',{name:'Close',exact:true}).click();
 await page.reload();await page.getByRole('button',{name:'Recordings',exact:true}).click();await openReplay();
 await page.screenshot({path:out+'/replay-after-reload.png',fullPage:false,timeout:60000});
 report.native_after=await physical();assert.deepEqual(report.native_after,report.native_before);assert.equal(report.errors.length,0);assert.equal(report.blocked.length,0);
 report.status='PASS_ACTUAL_NATIVE_SIM_VIDEO_STATE_ACTION_REPLAY_AFTER_RELOAD';
}catch(error){report.error=String(error);process.exitCode=1;if(page)await page.screenshot({path:out+'/failure.png',timeout:15000}).catch(()=>{});}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}
async function openReplay(){
 await page.locator('.task-row').filter({hasText:episode}).getByRole('button',{name:'Replay episode',exact:true}).click();
 const video=page.getByLabel('Saved native robot camera');await video.waitFor();
 await page.waitForFunction(()=>{const v=document.querySelector('video[aria-label="Saved native robot camera"]');return v&&v.readyState>=2&&v.videoWidth>0;});
 await page.getByText('Observation source:',{exact:false}).waitFor();
 const box=await video.boundingBox();assert(box);await video.click({position:{x:20,y:box.height-48}});
 await page.waitForFunction(()=>{const v=document.querySelector('video[aria-label="Saved native robot camera"]');return v&&!v.paused&&v.currentTime>.2;});
 await video.click({position:{x:20,y:box.height-48}});await page.waitForFunction(()=>document.querySelector('video[aria-label="Saved native robot camera"]').paused);
 report.videos.push(await video.evaluate(v=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,currentTime:v.currentTime,readyState:v.readyState,error:v.error?.message})));
 await page.getByRole('dialog').getByText('Excluded from training',{exact:false}).waitFor();const profile=report.receipt.provenance.profile;assert.equal(await page.locator('[role=dialog] table tbody tr').count(),profile.channels.length+(profile.state_channels||profile.channels).length);
}
async function physical(){const read=async(port,path)=>(await context.request.get('http://127.0.0.1:'+port+path)).json();const s=await read(8020,'/api/lab/status'),e=await read(8030,'/api/health'),r=await read(8030,'/api/lab/rosmaster/status');assert(!s.teleoperation.active&&!s.recording.active&&!e.armed&&!r.armed);return {studio_generation:s.hardware_stop_generation,studio_active:false,explorer_armed:false,ros_generation:r.generation,ros_armed:false};}
