import fs from 'node:fs';import assert from 'node:assert/strict';

export async function startDeployedRviz(context,page,out,{kind='shared',robot='so101',takeControl=true}={}){
 await page.getByRole('button',{name:'STOP simulation',exact:true}).click();
 const route='http://127.0.0.1:8090/api/lab/v1/simulation/'+kind;
 let passiveBefore=await(await context.request.get(route)).json(),until=Date.now()+15000;
 while(passiveBefore.owner!==null&&Date.now()<until){await page.waitForTimeout(100);passiveBefore=await(await context.request.get(route)).json();}
 assert.equal(passiveBefore.owner,null);assert(passiveBefore.paused&&!passiveBefore.held_input);
 await page.getByRole('button',{name:'Open RViz',exact:true}).click();
 const dialog=page.getByRole('dialog');await dialog.getByRole('heading',{name:'SIMULATION · '+robot.toUpperCase()+' · native RViz',exact:true}).waitFor();
 const frame=page.frameLocator('iframe[title="Native RViz sensor viewer"]');await frame.locator('#status').filter({hasText:'SIM · '+robot.toUpperCase()+' · native RViz · camera navigation only'}).waitFor({timeout:60000});
 const [view]=await Promise.all([context.waitForEvent('page'),dialog.getByRole('button',{name:'Open in separate view',exact:true}).click()]);
 await view.locator('#status').filter({hasText:'native RViz · camera navigation only'}).waitFor({timeout:30000});await dialog.waitFor({state:'hidden'});
 const passiveDuring=await(await context.request.get(route)).json();assert.equal(passiveDuring.owner,null);assert(passiveDuring.paused);assert.deepEqual(passiveSnapshot(passiveDuring),passiveSnapshot(passiveBefore));
 await page.bringToFront();if(takeControl)await page.getByRole('button',{name:'Take robot control',exact:true}).click();
 await view.waitForTimeout(2500);await view.screenshot({path:out+'/deployed-rviz-before.png'});
 const value={context,page:view,out,passiveBefore,passiveDuring,samples:[],errors:[]};value.timer=setInterval(async()=>{
  try{const start=Date.now(),r=await context.request.get('http://127.0.0.1:8090/api/lab/v1/rviz'),state=await r.json(),mem=fs.readFileSync('/proc/meminfo','utf8');value.samples.push({wall_ms:Date.now(),status_latency_ms:Date.now()-start,available_gib:Number(mem.match(/MemAvailable:\s+(\d+)/)[1])/1024**2,state:state.state,active:state.active});}
  catch(e){value.errors.push(String(e));}
 },1000);return value;
}

function passiveSnapshot(state){return {world_id:state.world_id,timeline_id:state.timeline_id,world:state.world,frames:state.frames,observation:state.observation,target:state.target};}

export async function stopDeployedRviz(value,main){
 clearInterval(value.timer);const png=await value.page.locator('canvas').evaluate(canvas=>canvas.toDataURL('image/png'));fs.writeFileSync(value.out+'/deployed-rviz-during-capture.png',Buffer.from(png.split(',')[1],'base64'));
 const raster=await value.page.locator('canvas').evaluate(canvas=>{const copy=document.createElement('canvas');copy.width=canvas.width;copy.height=canvas.height;const ctx=copy.getContext('2d');ctx.drawImage(canvas,0,0);const p=ctx.getImageData(400,80,500,500).data;let black=0;for(let i=0;i<p.length;i+=4)if(p[i]<3&&p[i+1]<3&&p[i+2]<3)black++;return{width:canvas.width,height:canvas.height,black_fraction:black/(p.length/4)};});
 await main.getByRole('button',{name:'Close RViz',exact:true}).click();await value.page.waitForFunction(()=>document.querySelector('#status')?.textContent.includes('disconnected'));await value.page.close();
 assert(value.samples.length>0);assert.equal(value.errors.length,0);assert(value.samples.every(s=>s.active&&s.state==='running'&&s.available_gib>=2));assert(raster.black_fraction<.95,'RViz GL viewport did not render');
 return {scope:'Actual deployed Open RViz, authenticated separate view and native simulation recording under load; all virtual motion only',samples:value.samples,errors:value.errors,raster,passiveBefore:value.passiveBefore,passiveDuring:value.passiveDuring,viewer_did_not_claim_control_or_advance_world:true,closed_via_visible_button:true};
}
