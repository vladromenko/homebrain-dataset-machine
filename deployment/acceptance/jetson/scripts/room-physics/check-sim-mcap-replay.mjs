import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';

const id=process.argv[2];assert.match(id||'',/^[a-f0-9]{32}$/);
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json')),base='http://127.0.0.1:8090';
const out='outputs/verification/sim-mcap-replay-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={scope:'Actual deployed saved SIM MCAP replay; no live simulator or physical actuation',capture_id:id,cases:[],blocked:[],errors:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox']}),ctx=await browser.newContext({viewport:{width:1440,height:1000}});let page;
try{
 await ctx.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});report.health=await json('/api/health');assert.equal(report.health.source_commit,stage.revision);assert(report.health.frontend.matches_backend);
 assert.equal((await state()).active,false);noWorkers();report.native_before=await physical();
 page=await ctx.newPage();page.setDefaultTimeout(30000);page.on('pageerror',e=>report.errors.push(String(e)));await page.route('**/*',guard);
 for(const robot of (process.env.HOMEBRAIN_TEST_REPLAY_ROBOTS||'so101,rosmaster,tank').split(',')){assert(['so101','rosmaster','tank'].includes(robot));await checkModel(robot);}
 noWorkers();report.native_after=await physical();assert.deepEqual(report.native_after,report.native_before);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);
 report.models_checked=report.cases.map(value=>value.robot);report.dds_checked=!!report.dds;report.status='PASS_ACTUAL_SIM_MCAP_RVIZ_SELECTED_REPLAY_AND_RELOAD';
}catch(error){report.error=String(error);report.stack=error.stack;process.exitCode=1;if(page){report.body=await page.locator('body').innerText().catch(String);await page.screenshot({path:out+'/failure.png'}).catch(()=>{});}}
finally{const current=await state().catch(()=>({}));if(current.active&&current.capture_id===id)await ctx.request.post(base+'/api/lab/v1/rviz/close',{data:{}}).catch(()=>{});fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}

async function json(route){const response=await ctx.request.get(base+route);assert(response.ok(),await response.text());return response.json();}
async function state(){return json('/api/lab/v1/rviz');}
function noWorkers(){let value='';try{value=execFileSync('pgrep',['-f','^.*python.* -m explorer4.sim.(worker|fleet_worker)'],{encoding:'utf8'}).trim();}catch(error){if(error.status!==1)throw error;}assert.equal(value,'','Replay must work without a live simulator');}

async function sensors(){
 await page.goto(base+'/lab');await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'TANK',exact:true})}).getByRole('button',{name:'Sensors',exact:true}).click();
 await page.getByRole('heading',{name:'Native sensor workspace',exact:true}).waitFor();
}

async function checkModel(robot){
 console.log('phase: actual saved MCAP RViz '+robot);await sensors();await page.reload();await sensors();
 const card=page.locator('.task-row').filter({hasText:id});await card.getByLabel('MCAP replay robot').selectOption(robot);
 await card.getByRole('button',{name:'Open MCAP in RViz',exact:true}).click();await ready(robot);
 const initial=await state();assert.equal(initial.domain,'REPLAY');assert.equal(initial.ros_domain,75);assert(initial.use_sim_time);assert.equal(initial.capture_id,id);assert(!initial.simulation);assert(initial.simulation_replay);
 if(report.cases.length===0){
  receiveReplay();await page.reload();await sensors();await card.getByLabel('MCAP replay robot').selectOption(robot);await card.getByRole('button',{name:'Open MCAP in RViz',exact:true}).click();await ready(robot);
  assert.equal((await state()).session_id,initial.session_id,'Reload should reopen the same native replay session');
 }
 await page.waitForTimeout(Number(process.env.HOMEBRAIN_TEST_REPLAY_WAIT_MS||7000));const frame=page.frameLocator('iframe[title="Native RViz sensor viewer"]');
 const raster=await frame.locator('canvas').evaluate(canvas=>{const copy=document.createElement('canvas');copy.width=canvas.width;copy.height=canvas.height;const c=copy.getContext('2d');c.drawImage(canvas,0,0);const p=c.getImageData(400,80,500,500).data;let black=0;for(let i=0;i<p.length;i+=4)if(p[i]<3&&p[i+1]<3&&p[i+2]<3)black++;return{width:canvas.width,height:canvas.height,black_fraction:black/(p.length/4)};});
 const image=await frame.locator('canvas').evaluate(c=>c.toDataURL('image/png'));fs.writeFileSync(out+'/'+robot+'-rviz.png',Buffer.from(image.split(',')[1],'base64'));assert.equal(raster.width,1280);assert.equal(raster.height,800);assert(raster.black_fraction<.95,'RViz viewport is blank');
 report.cases.push({robot,state:await state(),raster,reopened_after_reload:true});
 const [response]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/lab/v1/rviz/close'&&r.request().method()==='POST'),page.getByRole('button',{name:'Close RViz',exact:true}).click()]);assert.equal((await response.json()).active,false);await page.getByRole('dialog').waitFor({state:'hidden'});
}

async function ready(robot){
 await page.getByRole('dialog').getByRole('heading',{name:'REPLAY · '+robot.toUpperCase()+' · native RViz',exact:true}).waitFor();
 await page.frameLocator('iframe[title="Native RViz sensor viewer"]').locator('#status').filter({hasText:'native RViz · camera navigation only'}).waitFor({timeout:60000});
}

function receiveReplay(){
 const destination=path.resolve(out,'dds');fs.mkdirSync(destination);const folder=cfg.native_data_root+'/fleet-captures/'+id;
 const args=['run','--rm','--network','host','--read-only','--user','1000:1000','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','512m','--cpus','.5','--pids-limit','64','--tmpfs','/tmp:rw,nosuid,nodev,size=64m','-e','ROS_DOMAIN_ID=75','-e','ROS_LOCALHOST_ONLY=1','-e','ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST','-e','FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml','--mount','type=bind,src='+stage.release+'/deployment/rviz/fastdds-reader.xml,dst=/fastdds.xml,readonly','--mount','type=bind,src='+folder+',dst=/capture,readonly','--mount','type=bind,src='+path.resolve('work/room-physics/read-sim-replay-domain.py')+',dst=/check.py,readonly','--mount','type=bind,src='+destination+',dst=/result','sha256:e8a8404d72482acb26d106086c038e88b95750d8208afa02b7152d246625c9ae','python3','/check.py'];
 const output=execFileSync('docker',args,{encoding:'utf8',timeout:35000});fs.writeFileSync(out+'/dds-reader.log',output);report.dds=JSON.parse(fs.readFileSync(destination+'/report.json'));
 assert.equal(report.dds.status,'PASS_ACTUAL_SAVED_SIM_DDS_REPLAY_DOMAIN75_ORIGINAL_CLOCK');
}

async function guard(route){
 const request=route.request(),resource=new URL(request.url()).pathname;
 const open=resource==='/api/lab/v1/rviz'&&request.postDataJSON()?.capture_id===id;
 if(request.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context','/api/lab/v1/rviz/close'].includes(resource)&&!open){report.blocked.push({resource,method:request.method()});return route.abort('blockedbyclient');}
 return route.continue();
}

async function physical(){
 const read=async(port,route)=>(await ctx.request.get('http://127.0.0.1:'+port+route)).json();
 const studio=await read(8020,'/api/lab/status'),native=await read(8030,'/api/health'),ros=await read(8030,'/api/lab/rosmaster/status');
 assert(!studio.teleoperation.active&&!studio.recording.active&&!native.armed&&!ros.armed);
 return {studio_generation:studio.hardware_stop_generation,ros_generation:ros.generation,studio_active:false,explorer_armed:false,ros_armed:false};
}
