import fs from 'node:fs';import assert from 'node:assert/strict';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const base='http://127.0.0.1:18997',out='outputs/verification/sim-rviz-render-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const robot=process.env.HOMEBRAIN_RVIZ_ROBOT||'so101';
const report={scope:'Actual RViz render isolation using a paused existing native simulation; GET-only worker observation, no robot input or recording',probe_model:process.env.HOMEBRAIN_RVIZ_PROBE_MODEL||'selected',robot};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']}),context=await browser.newContext(),page=await context.newPage();
try{
 const state=await(await context.request.get('http://127.0.0.1:8038/observations/state')).json();report.before=state;
 await context.request.post(base+'/api/login',{data:{token:fs.readFileSync('work/rviz/candidate.key','utf8')}});
 const opened=await context.request.post(base+'/api/lab/v1/rviz',{data:{robot_id:robot,simulation_kind:'shared',world_id:state.world_id,timeline_id:state.timeline_id}});
 assert(opened.ok(),await opened.text());let value=await opened.json(),end=Date.now()+60000;
 while(value.state==='starting'&&Date.now()<end){await page.waitForTimeout(250);value=await(await context.request.get(base+'/api/lab/v1/rviz')).json();}
 assert.equal(value.state,'running',JSON.stringify(value));report.rviz=value;
 await page.goto(base+'/lab/rviz/');await page.locator('#status').filter({hasText:'native RViz · camera navigation only'}).waitFor({timeout:30000});
 report.images=[];
 for(let i=0;i<3;i++){
  await page.waitForTimeout(5000);await page.screenshot({path:out+'/render-'+i+'.png'});
  report.images.push(await page.locator('canvas').evaluate(canvas=>{const c=document.createElement('canvas');c.width=canvas.width;c.height=canvas.height;const ctx=c.getContext('2d');ctx.drawImage(canvas,0,0);const data=ctx.getImageData(400,80,500,500).data;let black=0;for(let j=0;j<data.length;j+=4)if(data[j]<3&&data[j+1]<3&&data[j+2]<3)black++;return{black_fraction:black/(data.length/4)};}));
 }
 report.after=await(await context.request.get('http://127.0.0.1:8038/observations/state')).json();assert.equal(report.after.simulation_time_ns,state.simulation_time_ns);
 assert(report.images.at(-1).black_fraction<.95,'Native RViz render area remains black');report.status='PASS_ACTUAL_NATIVE_RVIZ_RENDER';
}catch(e){report.error=String(e);process.exitCode=1;}
finally{await context.request.post(base+'/api/lab/v1/rviz/close',{data:{}}).catch(()=>{});await browser.close();fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,images:report.images,report:out+'/report.json'}));}
