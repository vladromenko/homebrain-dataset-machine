import fs from 'node:fs';import assert from 'node:assert/strict';
const base='http://127.0.0.1:18997';

export async function startSimRviz(browser,state,out,main){
 const context=await browser.newContext(),page=await context.newPage();
 assert((await context.request.post(base+'/api/login',{data:{token:fs.readFileSync('work/rviz/candidate.key','utf8')}})).ok());
 const opened=await context.request.post(base+'/api/lab/v1/rviz',{data:{robot_id:'so101',simulation_kind:'shared',world_id:state.world_id,timeline_id:state.timeline_id}});
 const value=await opened.json();assert(opened.ok(),JSON.stringify(value));let current=value,until=Date.now()+60000;
 while(current.state==='starting'&&Date.now()<until){await page.waitForTimeout(250);current=await (await context.request.get(base+'/api/lab/v1/rviz')).json();}
 assert.equal(current.state,'running',JSON.stringify(current));await page.goto(base+'/lab/rviz/');
 await page.locator('#status').filter({hasText:'SIM · SO101 · native RViz · camera navigation only'}).waitFor({timeout:30000});
 const canvas=page.locator('canvas');await page.waitForTimeout(5000);await page.screenshot({path:out+'/rviz-simulation-before.png'});
 const box=await canvas.boundingBox();await page.mouse.move(box.x+750,box.y+380);await page.mouse.down();await page.mouse.move(box.x+790,box.y+400,{steps:4});await page.mouse.up();
 await page.waitForTimeout(1000);await page.screenshot({path:out+'/rviz-simulation-orbit.png'});await main.bringToFront();
 const result={context,page,out,opened:current,samples:[],errors:[]};
 result.timer=setInterval(async()=>{try{const v=await(await context.request.get(base+'/api/lab/v1/rviz')).json();const mem=fs.readFileSync('/proc/meminfo','utf8');const available=Number(mem.match(/MemAvailable:\s+(\d+)/)[1])/1024**2;result.samples.push({wall_ms:Date.now(),available_gib:available,state:v.state,active:v.active});if(available<2){result.errors.push('Measured SIM viewer reserve below 2 GiB');await context.request.post(base+'/api/lab/v1/rviz/close',{data:{}});}}catch(e){result.errors.push(String(e));}},1000);
 return result;
}

export async function stopSimRviz(value){
 clearInterval(value.timer);await value.page.screenshot({path:value.out+'/rviz-simulation-after-capture.png'}).catch(()=>{});
 const closed=await(await value.context.request.post(base+'/api/lab/v1/rviz/close',{data:{}})).json();await value.context.close();
 const report={scope:'Actual standard RViz candidate/domain74 from native same MjData while deployed UI controls and recorder run; resource qualification, not yet installed button acceptance',opened:value.opened,samples:value.samples,errors:value.errors,closed};
 assert.equal(closed.active,false);assert(value.samples.length>0);assert.equal(value.errors.length,0);assert(value.samples.every(v=>v.active&&v.state==='running'));
 return report;
}
