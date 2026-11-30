import fs from 'node:fs';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {startDeployedRviz,stopDeployedRviz} from './room-physics/deployed-sim-rviz.mjs';
import {startSimMcap,finishSimMcap} from './room-physics/deployed-sim-mcap.mjs';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const robot=process.env.HOMEBRAIN_TEST_ROBOT||'rosmaster';assert(['so101','rosmaster','tank'].includes(robot));
const base='http://127.0.0.1:8090',out='outputs/verification/'+(robot==='rosmaster'?'mobile-arm':`individual-${robot}`)+'-ui-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={source:stage.revision,scope:`Actual deployed individual ${robot.toUpperCase()} simulation, native technical recording; no physical commands`,measurements:[],commands:[],blocked:[],errors:[]};
let deployedRviz=null,simMcap=null;const short=process.env.HOMEBRAIN_TEST_SHORT==='1';
const progress=setInterval(()=>fs.writeFileSync(out+'/progress.json',JSON.stringify(report,null,2)),1000);progress.unref();
const browserArgs=['--no-sandbox','--enable-webgl',...(process.env.HOMEBRAIN_TEST_GPU==='native'?['--use-gl=angle','--use-angle=gl-egl']:['--use-angle=swiftshader','--enable-unsafe-swiftshader'])];
report.browser_args=browserArgs;report.native_http_errors=[];const browser=await chromium.launch({headless:true,args:browserArgs});let context,page,owner;
try {
 context=await browser.newContext({viewport:{width:1440,height:1100}});await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const health=await json('/api/health');assert.equal(health.source_commit,stage.revision);assert(health.frontend.matches_backend);report.health=health;report.native_before=await physical();
 let previous='';try{previous=execFileSync('pgrep',['-f','^.*python.* -m explorer4.sim.(worker|fleet_worker)'],{encoding:'utf8'}).trim();}catch(error){if(error.status!==1)throw error;}assert.equal(previous,'','Preserve an existing simulation owner');
 page=await context.newPage();page.setDefaultTimeout(30000);await page.route('**/*',guard);page.on('pageerror',error=>report.errors.push(String(error)));
 page.on('response',async response=>{if(response.request().method()==='POST'&&response.url().includes('/api/lab/v1/simulation/')&&!response.ok())report.native_http_errors.push({status:response.status(),url:response.url(),wall_time_ms:Date.now(),body:await response.text().catch(String)});});
 console.log('phase: deployed individual '+robot+' world');await page.goto(base+'/lab');await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot.toUpperCase(),exact:true})}).getByRole('button',{name:'Simulation',exact:true}).click();
 await page.getByRole('button',{name:'Open simulation',exact:true}).click();await owned();const initial=await state();owner=initial.owner;
 const expected={so101:['so101_pick_place_sim',6],rosmaster:['rosmaster_mobile_arm_v1_sim',9],tank:['tank_dock_sim',2]}[robot];
 assert.equal(initial.profile,expected[0]);assert.equal(initial.control_schema.channels.length,expected[1]);assert.equal(initial.observation.length,expected[1]);assert.equal(initial.interaction_mode,'playground_v1');assert.deepEqual(initial.isolation.physical_actuators,[]);assert.equal(initial.isolation.ros_domain,74);
 const layout=initial.control_schema.layout,arm=layout.arm_channels;
 if(robot==='rosmaster')assert(await page.getByRole('button',{name:'Demonstrate',exact:true}).isDisabled());
 if(arm.length)assert.equal(await page.getByLabel('Simulation selected joint').locator('option').count(),6);report.initial=compact(initial);
 if(process.env.HOMEBRAIN_TEST_RVIZ==='1'){deployedRviz=await startDeployedRviz(context,page,out,{kind:'individual',robot});owner=(await waitState(s=>!!s.owner)).owner;}
 await move(robot==='so101'?'Equal':'KeyS',0,robot==='so101'?1:-1,'control_before_recording',900);await page.getByRole('button',{name:'STOP simulation',exact:true}).click();const stopped=await waitState(s=>s.paused&&!s.owner);await page.waitForTimeout(700);const stable=await state();assert.deepEqual(stable.observation,stopped.observation);assert.equal(stable.frames,stopped.frames);report.stop_before_recording={before:compact(stopped),after:compact(stable)};
 await page.getByRole('button',{name:'Take robot control',exact:true}).click();await owned();owner=(await state()).owner;
 await page.getByLabel('Simulation recording actor').selectOption('codex_agent');await page.getByRole('button',{name:'Start recording',exact:true}).click();report.recording_start=compact(await waitState(s=>s.recording));console.log('phase: named measured controls during native recording');
 if(process.env.HOMEBRAIN_TEST_MCAP==='1'){assert(deployedRviz);simMcap=await startSimMcap(context,page,report.recording_start,out,cfg.native_data_root,'individual');report.sim_mcap_started=simMcap;}
 if(short)await move(robot==='so101'?'Minus':'KeyW',0,robot==='so101'?-1:1,'during_recording',900);
 if(!short){
 const baseInputs=robot==='so101'?[]:robot==='tank'?[['KeyW',0,1],['KeyS',0,-1],['KeyA',2,1],['KeyD',2,-1]]:[['KeyW',0,1],['KeyS',0,-1],['KeyQ',1,1],['KeyE',1,-1],['KeyA',2,1],['KeyD',2,-1]];
 for(const [key,axis,direction] of baseInputs)await move(key,axis,direction,'base_during_recording',900);
 for(let joint=0;joint<arm.length;joint++){
  await page.getByLabel('Simulation selected joint').selectOption(String(joint));await page.waitForTimeout(450);
  await move('Equal',arm[joint],1,'joint_during_recording',900);await move('Minus',arm[joint],-1,'joint_during_recording',900);
 }
 if(arm.length){await pointer('Simulation Close gripper',layout.gripper_channel,layout.gripper_open_sign*-1);await pointer('Simulation Open gripper',layout.gripper_channel,layout.gripper_open_sign);}
 }
 if(simMcap){report.sim_mcap=await finishSimMcap(context,page,simMcap,out);const retained=await state();assert(retained.recording&&!retained.held_input);assert.equal(retained.owner,owner);report.recording_after_mcap_save=compact(retained);}
 if(deployedRviz){report.deployed_rviz=await stopDeployedRviz(deployedRviz,page);deployedRviz=null;const retained=await state();assert(retained.recording&&!retained.held_input);assert.equal(retained.owner,owner);report.recording_after_rviz_close=compact(retained);}
 await page.screenshot({path:out+'/nine-channel-recording.png',timeout:60000});await page.getByRole('button',{name:'Finish and save',exact:true}).click();console.log('phase: authoritative native save');const saved=await waitState(s=>s.episode&&!s.recording&&!s.finalizing,180000);report.saved=compact(saved);report.episode_id=saved.episode;
 const receipt=await json('/api/lab/v1/explorer-episodes/'+saved.episode);report.receipt=receipt;assert.equal(receipt.validation.readback,'PASS');assert.equal(receipt.provenance.hardware.capture_class,'TECHNICAL');assert.equal(receipt.provenance.hardware.recording_actor,'codex_agent');assert.equal(receipt.provenance.hardware.training_eligible,false);assert.equal(receipt.provenance.hardware.task_outcome,'unknown');assert.equal(receipt.provenance.profile.channels.length,expected[1]);assert.equal((receipt.provenance.profile.state_channels||receipt.provenance.profile.channels).length,expected[1]);
 if(simMcap)assert.equal(saved.saved_episodes.find(value=>value.episode_id===saved.episode).capture_id,report.sim_mcap.manifest.sim_observation_context.initial_native_state.native_recording.capture_id);
 await page.getByRole('button',{name:'Open saved episode',exact:true}).click();await replay();await page.getByRole('button',{name:'Close',exact:true}).click();
 const closeAt=Date.now();await page.getByRole('button',{name:'Close simulation',exact:true}).click({timeout:90000});await page.getByText('Simulation is closed.',{exact:true}).waitFor({timeout:90000});report.close_wall_ms=Date.now()-closeAt;
 await page.getByRole('button',{name:'Recordings',exact:true}).click();await page.reload();await page.getByRole('button',{name:'Recordings',exact:true}).click();await page.locator('.task-row').filter({hasText:saved.episode}).getByRole('button',{name:'Replay episode',exact:true}).click();await replay();report.reopened_after_reload=true;await page.screenshot({path:out+'/native-nine-channel-replay.png',timeout:60000});
 report.native_after=await physical();assert.deepEqual(report.native_after,report.native_before);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);assert.equal(report.native_http_errors.length,0);report.status='PASS_ACTUAL_INDIVIDUAL_'+robot.toUpperCase()+'_UI_NATIVE_RECORD_SAVE_RELOAD_REPLAY';
}catch(error){report.error=String(error);console.log('CHECK FAILED '+String(error));if(page)await page.screenshot({path:out+'/failure.png',timeout:60000}).catch(()=>{});process.exitCode=1;}
finally {
 if(deployedRviz)report.deployed_rviz=await stopDeployedRviz(deployedRviz,page).catch(error=>({error:String(error)}));
 if(page){for(const key of ['Equal','Minus','KeyW','KeyS','KeyA','KeyD','KeyQ','KeyE','BracketLeft','BracketRight'])await page.keyboard.up(key).catch(()=>{});await page.mouse.up().catch(()=>{});const finish=page.getByRole('button',{name:'Finish and save',exact:true});if(await finish.count()&&await finish.isEnabled()){await finish.click().catch(()=>{});await waitState(s=>!s.recording&&!s.finalizing,180000).catch(()=>{});}await page.getByRole('button',{name:'Close',exact:true}).click({timeout:1000}).catch(()=>{});const close=page.getByRole('button',{name:'Close simulation',exact:true});if(await close.count()&&await close.isEnabled())await close.click({timeout:90000}).catch(()=>{});}
 clearInterval(progress);fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,episode:report.episode_id,report:out+'/report.json'}));await browser.close();
}
async function json(path){const r=await context.request.get(base+path);assert(r.ok(),path+' '+r.status()+': '+(await r.text()).slice(0,300));return r.json();}
async function state(){return json('/api/lab/v1/simulation/individual');}
function compact(s){const {rgb,...rest}=s;return rest;}
async function owned(){await page.getByText('Robot control belongs to this page.',{exact:true}).waitFor({timeout:180000});}
async function waitState(predicate,ms=20000){let value,end=Date.now()+ms;while(Date.now()<end){value=await state();if(value.error)throw Error(value.error);if(predicate(value))return value;await page.waitForTimeout(150);}throw Error('Native action not acknowledged: '+JSON.stringify(compact(value)));}
function isBase(axis){return robot!=='so101'&&axis<3;}
function position(s,axis){return isBase(axis)?s.simulator_diagnostics.pose[axis]:s.observation[axis];}
async function move(key,axis,direction,kind,ms){
 await page.getByRole('button',{name:robot==='tank'?'Simulation Forward':'Simulation +',exact:true}).focus();if(isBase(axis))await waitState(s=>s.simulator_diagnostics.velocity.every(x=>Math.abs(x)<.001));const before=await state();await page.keyboard.down(key);await page.waitForTimeout(ms);const during=await state();await page.keyboard.up(key);await page.waitForTimeout(550);const after=await state();
 const displacement=position(during,axis)-position(before,axis);report.measurements.push({kind,key,axis,direction,displacement,before:compact(before),during:compact(during),after:compact(after),time_ms:Date.now()});
 assert(displacement*direction>(isBase(axis)?.001:.02),`No measured ${direction} response in channel ${axis}: ${displacement}`);assert.equal(after.held_input,false);assert.equal(after.owner,owner);if(kind.includes('during_recording'))assert(after.recording);
 if(robot==='rosmaster'&&isBase(axis))for(let channel=3;channel<9;channel++)assert(Math.abs(after.target[channel]-Math.max(before.limits[0][channel],Math.min(before.limits[1][channel],before.target[channel])))<1e-5,'Base input changed an inactive arm goal');
}
async function pointer(name,axis,direction){
 const button=page.getByRole('button',{name,exact:true});await button.scrollIntoViewIfNeeded();const box=await button.boundingBox();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);const before=await state();await page.mouse.down();await page.waitForTimeout(900);const during=await state();await page.mouse.up();await page.waitForTimeout(550);const after=await state();const displacement=position(during,axis)-position(before,axis);
 report.measurements.push({kind:'gripper_pointer_during_recording',name,axis,direction,displacement,before:compact(before),during:compact(during),after:compact(after)});assert(displacement*direction>.02);assert.equal(after.held_input,false);assert(after.recording);assert.equal(after.owner,owner);
}
async function replay(){const video=page.getByLabel('Saved native robot camera');await video.waitFor();await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&v.readyState>=2&&v.videoWidth>0;},{},{timeout:60000});const box=await video.boundingBox();await video.click({position:{x:20,y:box.height-48}});await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&!v.paused&&v.currentTime>.2;});await video.click({position:{x:20,y:box.height-48}});await page.waitForFunction(()=>document.querySelector('video')?.paused);report.replay=await video.evaluate(v=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,currentTime:v.currentTime}));}
async function guard(route){const q=route.request(),path=new URL(q.url()).pathname,b=q.postDataJSON();const sim=path==='/api/lab/v1/simulation/individual'&&['start','claim','profile','heartbeat','neutral','input','release','pause','record','finish','close'].includes(b?.command);const rviz=process.env.HOMEBRAIN_TEST_RVIZ==='1'&&['/api/lab/v1/rviz','/api/lab/v1/rviz/close'].includes(path);const mcap=process.env.HOMEBRAIN_TEST_MCAP==='1'&&path==='/api/lab/v1/observation-capture'&&b?.actor==='codex_agent'&&b.seconds===15&&b.simulation?.kind==='individual'&&b.simulation.world_id===report.recording_start?.world_id&&b.simulation.timeline_id===report.recording_start?.timeline_id;if(q.method()!=='GET'&&!sim&&!rviz&&!mcap&&!['/api/lab/v1/select','/api/lab/v1/view-context','/lab/viewer/individual/ready'].includes(path)){report.blocked.push({path,body:b});return route.abort('blockedbyclient');}if(sim)report.commands.push({body:b,time_ms:Date.now()});return route.continue();}
async function physical(){const read=async(port,path)=>(await context.request.get('http://127.0.0.1:'+port+path)).json();const s=await read(8020,'/api/lab/status'),e=await read(8030,'/api/health'),r=await read(8030,'/api/lab/rosmaster/status');assert(!s.teleoperation.active&&!s.recording.active&&!e.armed&&!r.armed);return{studio_generation:s.hardware_stop_generation,ros_generation:r.generation,explorer_armed:false,ros_armed:false};}
