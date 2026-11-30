import fs from 'node:fs';import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
import {startDeployedRviz,stopDeployedRviz} from './deployed-sim-rviz.mjs';
import {startSimMcap,finishSimMcap} from './deployed-sim-mcap.mjs';

const robot=process.argv[2]||'rosmaster';assert(['so101','rosmaster','tank'].includes(robot));
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json')),base='http://127.0.0.1:8090';
const out='outputs/verification/paused-'+robot+'-sim-mcap-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={scope:'Actual deployed paused native simulator; late MCAP subscriber, no simulation input/trajectory or physical commands',robot,commands:[],blocked:[],errors:[]};
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--enable-webgl','--use-gl=angle','--use-angle=gl-egl']}),ctx=await browser.newContext({viewport:{width:1440,height:1100}});let page,view;
try{
 await ctx.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});report.health=await json('/api/health');assert.equal(report.health.source_commit,stage.revision);assert(report.health.frontend.matches_backend);report.physical_before=await physical();
 let workers='';try{workers=execFileSync('pgrep',['-f','^.*python.* -m explorer4.sim.(worker|fleet_worker)'],{encoding:'utf8'}).trim();}catch(error){if(error.status!==1)throw error;}assert.equal(workers,'','Preserve an existing virtual world');
 page=await ctx.newPage();page.setDefaultTimeout(30000);await page.route('**/*',guard);page.on('pageerror',error=>report.errors.push(String(error)));
 await page.goto(base+'/lab');await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot.toUpperCase(),exact:true})}).getByRole('button',{name:'Simulation',exact:true}).click();await page.getByRole('button',{name:'Open simulation',exact:true}).click();await page.getByText('Robot control belongs to this page.',{exact:true}).waitFor({timeout:180000});
 view=await startDeployedRviz(ctx,page,out,{kind:'individual',robot,takeControl:false});report.paused_before=await state();assert(report.paused_before.paused&&!report.paused_before.owner&&!report.paused_before.held_input&&!report.paused_before.recording);assert.equal(report.paused_before.frames,0);
 const capture=await startSimMcap(ctx,page,report.paused_before,out,cfg.native_data_root,'individual');report.capture_id=capture.id;
 report.capture=await finishSimMcap(ctx,page,capture,out,'bounded_duration_finished',false);report.paused_after=await state();assert.deepEqual(snapshot(report.paused_after),snapshot(report.paused_before));
 const manifest=report.capture.manifest;assert.equal(manifest.sim_observation_context.initial_native_state.simulation_time_ns,0);assert(manifest.streams['/tf'].count>0);
 report.viewer=await stopDeployedRviz(view,page);view=null;await page.getByRole('button',{name:'Close simulation',exact:true}).click({timeout:60000});await page.getByText('Simulation is closed.',{exact:true}).waitFor({timeout:90000});
 report.physical_after=await physical();assert.deepEqual(report.physical_after,report.physical_before);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.status='PASS_ACTUAL_PAUSED_SIM_MCAP_LATE_SUBSCRIBER_ALL_TOPICS_AND_ZERO_CLOCK';
}catch(error){report.error=String(error);report.stack=error.stack;process.exitCode=1;if(page)await page.screenshot({path:out+'/failure.png'}).catch(()=>{});}
finally{if(view)report.viewer=await stopDeployedRviz(view,page).catch(error=>({error:String(error)}));if(page){const close=page.getByRole('button',{name:'Close simulation',exact:true});if(await close.count()&&await close.isEnabled())await close.click({timeout:90000}).catch(()=>{});}fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,capture:report.capture_id,report:out+'/report.json'}));await browser.close();}

async function json(path){const response=await ctx.request.get(base+path);assert(response.ok(),await response.text());return response.json();}
async function state(){return json('/api/lab/v1/simulation/individual');}
function snapshot(value){return {world:value.world_id,timeline:value.timeline_id,paused:value.paused,owner:value.owner,frames:value.frames,observation:value.observation,target:value.target,held:value.held_input};}
async function guard(route){
 const request=route.request(),path=new URL(request.url()).pathname,body=request.postDataJSON();
 const sim=path==='/api/lab/v1/simulation/individual'&&['start','claim','profile','neutral','heartbeat','release','close'].includes(body?.command);
 const mcap=path==='/api/lab/v1/observation-capture'&&body?.seconds===15&&body.actor==='codex_agent'&&body.simulation?.kind==='individual'&&body.simulation.world_id===report.paused_before?.world_id&&body.simulation.timeline_id===report.paused_before?.timeline_id;
 if(request.method()!=='GET'&&!sim&&!mcap&&!['/api/lab/v1/select','/api/lab/v1/view-context','/lab/viewer/individual/ready','/api/lab/v1/rviz','/api/lab/v1/rviz/close'].includes(path)){report.blocked.push({path,body});return route.abort('blockedbyclient');}
 if(sim)report.commands.push(body);return route.continue();
}
async function physical(){
 const read=async(port,path)=>(await ctx.request.get('http://127.0.0.1:'+port+path)).json();const studio=await read(8020,'/api/lab/status'),native=await read(8030,'/api/health'),ros=await read(8030,'/api/lab/rosmaster/status');assert(!studio.teleoperation.active&&!studio.recording.active&&!native.armed&&!ros.armed);
 return {studio_generation:studio.hardware_stop_generation,ros_generation:ros.generation,physical_armed:false,physical_writers:false};
}
