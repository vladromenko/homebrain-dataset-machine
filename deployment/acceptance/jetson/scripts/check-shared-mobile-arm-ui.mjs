import fs from 'node:fs';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {classifyReleasedInputs} from './room-physics/check-released-packets.mjs';
import {startSimRos,stopSimRos} from './room-physics/sim-ros-prototype.mjs';
import {startSimRviz,stopSimRviz} from './room-physics/sim-rviz-candidate.mjs';
import {startDeployedRviz,stopDeployedRviz} from './room-physics/deployed-sim-rviz.mjs';
import {startSimMcap,finishSimMcap} from './room-physics/deployed-sim-mcap.mjs';
import {traceSimulation} from './room-physics/sim-transport-trace.mjs';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json')),cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const base='http://127.0.0.1:8090',out='outputs/verification/shared-mobile-arm-recording-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={source:stage.revision,scope:'Actual deployed shared MuJoCo UI; versioned mobile ROSMASTER arm,three virtual robots and fixed cameras; TECHNICAL codex check; no physical actuation',requests:[],blocked:[],errors:[],measurements:[],replays:[]};
report.short_scene_recording_check=process.env.HOMEBRAIN_TEST_SHORT==='1';
report.viewer_close_diagnostic_only=process.env.HOMEBRAIN_TEST_CLOSE_DIAGNOSTIC==='1';
if(report.viewer_close_diagnostic_only)assert(report.short_scene_recording_check&&process.env.HOMEBRAIN_TEST_RVIZ==='1'&&process.env.HOMEBRAIN_TEST_MCAP==='1');
let rosPrototype=null;
let rvizCandidate=null;
let deployedRviz=null;
let simMcap=null;
let stopTrace=null;
const progress=setInterval(()=>fs.writeFileSync(out+'/progress.json',JSON.stringify(report,null,2)),1000);progress.unref();
const browserArgs=['--no-sandbox','--enable-webgl',...(process.env.HOMEBRAIN_TEST_GPU==='native'?['--use-gl=angle','--use-angle=gl-egl']:['--use-angle=swiftshader','--enable-unsafe-swiftshader'])];
report.browser_args=browserArgs;report.native_http_errors=[];const browser=await chromium.launch({headless:true,args:browserArgs});let context,page,owner,delayNextInput=false;
try {
 context=await browser.newContext({viewport:{width:1440,height:1000}});await context.request.post(base+'/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 report.installed=await json('/api/health');assert.equal(report.installed.source_commit,stage.revision);assert(report.installed.frontend.matches_backend);report.native_before=await physical();
 let previous='';try{previous=execFileSync('pgrep',['-f','^.*python.* -m explorer4.sim.(worker|fleet_worker)'],{encoding:'utf8'}).trim();}catch(error){if(error.status!==1)throw error;}assert.equal(previous,'','Preserve an existing simulation owner');
 page=await context.newPage();page.setDefaultTimeout(30000);await page.route('**/*',guard);page.on('pageerror',error=>report.errors.push(String(error)));
 if(process.env.HOMEBRAIN_TEST_TRACE==='1')stopTrace=await traceSimulation(page,context,report,'shared');
 page.on('response',async response=>{if(response.request().method()==='POST'&&response.url().includes('/api/lab/v1/simulation/')&&!response.ok())report.native_http_errors.push({status:response.status(),url:response.url(),command:response.request().postDataJSON()?.command,arguments:response.request().postDataJSON()?.arguments,wall_time_ms:Date.now(),body:await response.text().catch(String)});});
 console.log('phase: deployed shared world');await page.goto(base+'/lab');await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Simulation',exact:true}).click();
 await page.getByLabel('Simulation world').selectOption('shared');await page.getByRole('button',{name:'Open simulation',exact:true}).click();
 await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.__homebrainNativeViewer?.readySent,{},{timeout:180000});
 report.webgl=await page.evaluate(()=>{const canvas=document.querySelector('iframe')?.contentDocument?.querySelector('canvas'),gl=canvas?.getContext('webgl2')||canvas?.getContext('webgl'),ext=gl?.getExtension('WEBGL_debug_renderer_info');return ext?{vendor:gl.getParameter(ext.UNMASKED_VENDOR_WEBGL),renderer:gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)}:null;});
 await page.getByRole('button',{name:'Take robot control',exact:true}).click();const initial=await waitState(s=>!!s.owner);owner=initial.owner;report.initial=compact(initial);
 assert.equal(initial.world.profile,'fleet_lab_mobile_arm_v1');assert.equal(initial.world.robots.rosmaster.profile,'rosmaster_mobile_arm_v1_sim');assert.equal(initial.interaction_mode,'playground_v1');assert(initial.isolation.python_transport_guard_active);assert.equal(initial.isolation.ros_domain,74);assert.deepEqual(initial.isolation.physical_actuators,[]);
 if(process.env.HOMEBRAIN_TEST_SCENE)await selectRoom(process.env.HOMEBRAIN_TEST_SCENE);
 if(process.env.HOMEBRAIN_TEST_ROS==='1'){rosPrototype=await startSimRos(await state(),out,page);report.ros_observer=rosPrototype;}
 if(process.env.HOMEBRAIN_TEST_RVIZ_CANDIDATE==='1'){rvizCandidate=await startSimRviz(browser,await state(),out,page);report.rviz_candidate_opened=rvizCandidate.opened;}
 if(process.env.HOMEBRAIN_TEST_RVIZ==='1'){deployedRviz=await startDeployedRviz(context,page,out);owner=(await waitState(s=>!!s.owner)).owner;}
 await jog('SO101','positive','Equal',0,.03);await page.getByRole('button',{name:'STOP simulation',exact:true}).click();const stopped=await waitState(s=>s.paused&&s.owner===null);await page.waitForTimeout(500);assert.deepEqual((await state()).world,stopped.world);report.stop_before_recording=compact(stopped);
 await page.getByRole('button',{name:'Take robot control',exact:true}).click();await page.getByLabel('Simulation recording actor').selectOption('codex_agent');owner=(await waitState(s=>!!s.owner)).owner;
 console.log('phase: three-camera native capture');await page.getByRole('button',{name:'Start recording',exact:true}).click();const recording=await waitState(s=>s.recording);assert.equal(recording.owner,owner);assert.equal(recording.recording_actor,'codex_agent');report.recording_start=compact(recording);
 const canvas=page.frameLocator('iframe').locator('canvas').first();await canvas.scrollIntoViewIfNeeded();const b=await canvas.boundingBox();await page.mouse.move(b.x+b.width*.5,b.y+b.height*.5);await page.mouse.down({button:'right'});await page.mouse.move(b.x+b.width*.57,b.y+b.height*.54,{steps:2});await page.mouse.up({button:'right'});await page.waitForTimeout(300);const camera=await state();assert(camera.recording);assert.equal(camera.owner,owner);report.camera_navigation=compact(camera);
 if(process.env.HOMEBRAIN_TEST_EXPIRY==='1')await expiryCheck();
 if(process.env.HOMEBRAIN_TEST_MCAP==='1'){assert(deployedRviz,'The MCAP check requires the deployed native SIM sensor source');simMcap=await startSimMcap(context,page,recording,out,cfg.native_data_root);report.sim_mcap_started=simMcap;}
 if(!report.viewer_close_diagnostic_only)await jog('SO101','negative','Minus',0,-.03);
 if(!report.short_scene_recording_check){
 await page.getByLabel('Shared simulation robot').selectOption('rosmaster');await waitState(s=>s.selected==='rosmaster');await jog('ROSMASTER mobile base + arm','positive','Equal',3,.03);await jog('ROSMASTER mobile base + arm','negative','Minus',3,-.03);
 for(const [direction,key,index,threshold] of [['backward','KeyS',0,-.001],['forward','KeyW',0,.001],['strafe left','KeyQ',1,.001],['strafe right','KeyE',1,-.001],['turn left','KeyA',2,.001],['turn right','KeyD',2,-.001]])await jog('ROSMASTER mobile base + arm',direction,key,index,threshold,'rosmaster');
 await jog('ROSMASTER mobile base + arm','close gripper','BracketLeft',8,.03);await jog('ROSMASTER mobile base + arm','open gripper','BracketRight',8,-.03);
 await page.getByLabel('Shared simulation robot').selectOption('tank');await waitState(s=>s.selected==='tank');
 await jog('TANK','forward','KeyW',0,.0001,true);await jog('TANK','backward','KeyS',0,-.0001,true);await jog('TANK','turn left','KeyA',2,.0001,true);await jog('TANK','turn right','KeyD',2,-.0001,true);
 }
 if(simMcap&&process.env.HOMEBRAIN_TEST_MCAP_INTERRUPT==='1'){report.deployed_rviz=await stopDeployedRviz(deployedRviz,page);deployedRviz=null;report.mcap_producer_closed_while_recording=true;}
 if(simMcap){report.sim_mcap=await finishSimMcap(context,page,simMcap,out,report.mcap_producer_closed_while_recording?'native_observer_closed':'bounded_duration_finished');const retained=await state();assert(retained.recording&&!retained.held_input);assert.equal(retained.owner,owner);report.recording_after_mcap_save=compact(retained);}
 if(deployedRviz){report.deployed_rviz=await stopDeployedRviz(deployedRviz,page);deployedRviz=null;const retained=await state();assert(retained.recording&&!retained.held_input);assert.equal(retained.owner,owner);report.recording_after_rviz_close=compact(retained);}
 const released=await state();assert(released.recording&&!released.held_input);assert.equal(released.owner,owner);assert.equal(released.world_id,recording.world_id);assert.equal(released.timeline_id,recording.timeline_id);
 console.log('phase: native group finalization');await page.getByRole('button',{name:'Finish and save',exact:true}).click();const saved=await waitSaved();report.saved=compact(saved);report.group=saved.shared_episode;assert.equal(saved.owner,owner);
 const group=await json('/api/lab/v1/explorer-shared-episodes/'+report.group.group_episode_id);report.authoritative_group=group;assert.equal(group.readback,'PASS');assert.equal(group.training_eligible,false);assert.equal(group.recording_actor,'codex_agent');assert.equal(Object.keys(group.native_episodes).length,3);
 if(simMcap)assert(report.sim_mcap.manifest.native_recording_contexts.some(value=>value.active&&value.group_episode_id===group.group_episode_id));
 for(const [name,id] of Object.entries(group.native_episodes)){const receipt=await json('/api/lab/v1/explorer-episodes/'+id);assert.equal(receipt.validation.readback,'PASS');assert.equal(receipt.episode.frames,group.frames);assert.equal(receipt.provenance.profile.fps,20);assert.equal(receipt.provenance.hardware.shared_world_episode_id,group.group_episode_id);}
 if(rosPrototype){report.ros_observer=await stopSimRos(rosPrototype);assert.equal(report.ros_observer.receiver_report?.status,'PASS_ACTUAL_DOMAIN74_NATIVE_SENSOR_DDS_CLOCK_TF');rosPrototype=null;}
 if(rvizCandidate){report.rviz_candidate=await stopSimRviz(rvizCandidate);rvizCandidate=null;}
 if(deployedRviz){report.deployed_rviz=await stopDeployedRviz(deployedRviz,page);deployedRviz=null;}
 await page.getByRole('button',{name:'Close simulation',exact:true}).click({timeout:60000});await page.getByRole('button',{name:'Recordings',exact:true}).click();await page.reload();await page.getByRole('button',{name:'Recordings',exact:true}).click();
 const card=page.locator('.shared-episode').filter({hasText:group.group_episode_id});await card.waitFor();
 for(const name of ['SO101','ROSMASTER','TANK']){await card.getByRole('button',{name:`Replay ${name} camera`,exact:true}).click();await replay(name);await page.getByRole('button',{name:'Close',exact:true}).click();}
 report.reopened_group_after_reload=true;await page.screenshot({path:out+'/shared-group-after-reload.png',timeout:60000});report.native_after=await physical();assert.deepEqual(report.native_after,report.native_before);assert.equal(report.blocked.length,0);assert.equal(report.errors.length,0);report.expected_native_rejections=classifyReleasedInputs(report);assert.equal(report.expected_native_rejections.length,report.native_http_errors.length);report.status=report.viewer_close_diagnostic_only?'PASS_SCOPED_VIEWER_CLOSE_DIAGNOSTIC_NO_RECORDED_CONTROL_QUALIFICATION':'PASS_ACTUAL_SHARED_SIMULATION_CONTROLS_NATIVE_GROUP_SAVE_RELOAD_REPLAY';
}catch(error){report.error=String(error);report.visible_errors=page?await page.locator('[role=alert],.error').allTextContents().catch(()=>[]):[];fs.writeFileSync(out+'/failure-interim.json',JSON.stringify(report,null,2));console.log('CHECK FAILED: '+String(error));if(page){if(await page.getByRole('button',{name:'Close simulation',exact:true}).count())await cleanup();await page.screenshot({path:out+'/failure.png',timeout:60000}).catch(()=>{});}process.exitCode=1;}
finally {if(stopTrace&&page&&!page.isClosed())await stopTrace();if(rosPrototype)report.ros_observer=await stopSimRos(rosPrototype);if(rvizCandidate)report.rviz_candidate=await stopSimRviz(rvizCandidate).catch(e=>({error:String(e)}));if(deployedRviz)report.deployed_rviz=await stopDeployedRviz(deployedRviz,page).catch(e=>({error:String(e)}));if(page&&!page.isClosed()){await page.getByRole('button',{name:'Close',exact:true}).click({timeout:1000}).catch(()=>{});const close=page.getByRole('button',{name:'Close simulation',exact:true});if(await close.count()&&await close.isEnabled())await close.click({timeout:90000}).catch(()=>{});}clearInterval(progress);fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,report:out+'/report.json'}));await browser.close();}
async function json(path){const r=await context.request.get(base+path);assert(r.ok(),path+' '+r.status()+': '+(await r.text()).slice(0,300));return r.json();}
async function state(){return json('/api/lab/v1/simulation/shared');}
function compact(s){const {rgb,world,...rest}=s;return {...rest,world:{time_s:world?.time_s,robots:world?.robots,operator:world?.operator}};}
async function waitState(predicate){let value=await state(),end=Date.now()+15000;while(!predicate(value)&&Date.now()<end){if(value.error)throw Error(value.error);await page.waitForTimeout(150);value=await state();}assert(predicate(value),'Native state did not acknowledge the visible action');return value;}
async function jog(robot,direction,key,index,threshold,basePose=false){
 await page.getByRole('heading',{name:`Robot control · ${robot}`,exact:true}).scrollIntoViewIfNeeded();const focus=page.getByRole('button',{name:basePose?'Simulation Forward':'Simulation +',exact:true});await focus.focus();
 const agent=basePose===true?'tank':basePose;
 if(basePose)await waitState(s=>s.simulator_diagnostics[agent].velocity.every(x=>Math.abs(x)<.001));
 const before=await state(),values=s=>basePose?s.simulator_diagnostics[agent].pose:s.observation;let during,delta=0,acceptedAt=null;const pressed=Date.now();await page.keyboard.down(key);
 try{let end=Date.now()+2500;while(Date.now()<end){await page.waitForTimeout(100);during=await state();if(during.owner!==owner||during.error){report.failed_pulse={robot,direction,key,index,pressed_wall_ms:pressed,observed_wall_ms:Date.now(),before:compact(before),during:compact(during)};throw Error('Native control owner changed during bounded virtual input: '+JSON.stringify({stop_reason:during.stop_reason,error:during.error,input_receipt:during.input_receipt}));}delta=values(during)[index]-values(before)[index];if(during.held_input&&acceptedAt===null)acceptedAt=during.world.time_s;if(during.held_input&&acceptedAt!==null&&during.world.time_s-acceptedAt>=.25&&(threshold>0?delta>threshold:delta<threshold))end=0;}}
 finally{await page.keyboard.up(key);}
 await page.waitForTimeout(600);const after=await state();report.measurements.push({robot,direction,key,delta,index,held_wall_ms:Date.now()-pressed,held_simulation_s:acceptedAt===null?0:during.world.time_s-acceptedAt,kind:basePose?'integrated_MjData_planar_pose':'simulated_joint_position',before:compact(before),during:compact(during),after:compact(after)});
 assert(acceptedAt!==null&&during.world.time_s-acceptedAt>=.25,'Sustained native virtual input was not observed for five control frames');assert(threshold>0?delta>threshold:delta<threshold,`${robot} ${direction} measured displacement ${delta} is inconsistent with the command`);assert.equal(after.held_input,false);if(before.recording){assert(after.recording);assert.equal(after.owner,owner);}
 if(basePose==='rosmaster')for(let channel=3;channel<9;channel++)assert(Math.abs(after.target[channel]-Math.max(before.limits[0][channel],Math.min(before.limits[1][channel],before.target[channel])))<1e-5,'Base input changed an inactive arm goal');
}
async function waitSaved(){let s=await state(),end=Date.now()+240000;while((s.finalizing||s.recording||!s.shared_episode)&&Date.now()<end){if(s.error)throw Error(s.error);await page.waitForTimeout(500);s=await state();}assert(s.shared_episode&&!s.finalizing,'Native shared save did not complete');return s;}
async function replay(name){const video=page.getByLabel('Saved native robot camera');await video.waitFor();await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&v.readyState>=2&&v.videoWidth>0;},{},{timeout:60000});const box=await video.boundingBox();await video.click({position:{x:20,y:box.height-48}});await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&!v.paused&&v.currentTime>.2;});await video.click({position:{x:20,y:box.height-48}});await page.waitForFunction(()=>document.querySelector('video')?.paused);report.replays.push({robot:name,...await video.evaluate(v=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,currentTime:v.currentTime,error:v.error?.message}))});}
async function guard(route){const q=route.request(),path=new URL(q.url()).pathname,b=q.postDataJSON();const sim=path==='/api/lab/v1/simulation/shared'&&['start','claim','scene','select','heartbeat','release','close','pause','record','finish','input','neutral'].includes(b?.command);const rviz=process.env.HOMEBRAIN_TEST_RVIZ==='1'&&['/api/lab/v1/rviz','/api/lab/v1/rviz/close'].includes(path);const mcap=process.env.HOMEBRAIN_TEST_MCAP==='1'&&path==='/api/lab/v1/observation-capture'&&b?.actor==='codex_agent'&&b.seconds===15&&b.simulation?.kind==='shared'&&b.simulation.world_id===report.recording_start?.world_id&&b.simulation.timeline_id===report.recording_start?.timeline_id;if(q.method()!=='GET'&&!['/api/lab/v1/select','/api/lab/v1/view-context','/lab/viewer/shared/ready'].includes(path)&&!sim&&!rviz&&!mcap){report.blocked.push({path,method:q.method(),body:b});return route.abort('blockedbyclient');}if(sim)report.requests.push({command:b.command,arguments:b.arguments,wall_time_ms:Date.now()});if(sim&&b.command==='input'&&delayNextInput){delayNextInput=false;report.delayed_input={arguments:b.arguments,wall_time_ms:Date.now(),delay_ms:1000};await page.waitForTimeout(1000);}await route.continue();}
async function physical(){const read=async(port,path)=>(await context.request.get('http://127.0.0.1:'+port+path)).json();const s=await read(8020,'/api/lab/status'),e=await read(8030,'/api/health'),r=await read(8030,'/api/lab/rosmaster/status');assert(!s.teleoperation.active&&!s.recording.active&&!e.armed&&!r.armed);return {studio_generation:s.hardware_stop_generation,studio_active:false,explorer_armed:false,ros_generation:r.generation,ros_armed:false};}
async function cleanup(){try{const s=await state();if(s.recording&&s.owner===owner){await context.request.post(base+'/api/lab/v1/simulation/shared',{data:{command:'finish',arguments:{operator:owner}}});report.cleanup_save=compact(await waitSaved());}else if(s.finalizing)report.cleanup_save=compact(await waitSaved());}catch(error){report.cleanup_error=String(error);}}

async function expiryCheck(){
 console.log('phase: isolated delayed-input expiry during capture');await page.getByRole('button',{name:'Simulation +',exact:true}).focus();
 const before=await state();await page.keyboard.down('Equal');
 try{
  const moving=await waitState(s=>s.held_input);delayNextInput=true;
  const expired=await waitState(s=>s.input_receipt?.reason==='input_expired');
  await page.getByText('Held simulation input expired and was cleared. Press the control again.',{exact:true}).waitFor();
  const requestCount=report.requests.filter(r=>r.command==='input').length;
  await page.keyboard.down('Equal');await page.waitForTimeout(850);const stable=await state();
  assert.equal(stable.owner,owner);assert(stable.recording);assert(!stable.held_input);assert.equal(stable.world_id,before.world_id);assert.equal(stable.timeline_id,before.timeline_id);
  assert.deepEqual(stable.target,expired.target);assert.equal(report.requests.filter(r=>r.command==='input').length,requestCount);
  report.expiry_check={before:compact(before),moving:compact(moving),expired:compact(expired),after_repeated_old_key:compact(stable),delayed_input:report.delayed_input,owner_and_recording_retained:true,obsolete_key_did_not_resume:true};
 }finally{delayNextInput=false;await page.keyboard.up('Equal');}
}

async function selectRoom(name){
 console.log('phase: native private scene '+name);const before=await state();
 const [response]=await Promise.all([page.waitForResponse(r=>r.request().method()==='POST'&&r.url().includes('/api/lab/v1/simulation/shared')&&r.request().postDataJSON()?.command==='scene'),page.getByLabel('Simulation scene').selectOption(name)]);
 const prepared=await response.json();assert(response.ok(),JSON.stringify(prepared));assert.equal(prepared.owner,null);assert(prepared.paused);assert.equal(prepared.view_preparation_owner,owner);assert(prepared.view_preparation_id);
 await page.getByText('Scene preview only. Select Take robot control before moving or recording.',{exact:true}).waitFor();assert(await page.getByRole('button',{name:'STOP simulation',exact:true}).isEnabled());
 report.passive_room_preparation={response:compact(prepared),motion_owner_released:true,stop_enabled:true};
 let current=await state(),deadline=Date.now()+180000;
 while((current.requested_scene||current.scene!==name)&&Date.now()<deadline){if(current.error)throw Error(current.error);if(!current.requested_scene&&current.scene!==name&&!current.view_preparation_id)throw Error('Native scene preparation cancelled: '+current.stop_reason);await page.waitForTimeout(300);current=await state();}
 assert.equal(current.scene,name);assert(!current.requested_scene);assert.notEqual(current.world_id,before.world_id);assert(current.paused);
 await page.waitForFunction(world=>{const f=document.querySelector('iframe');return f?.dataset.worldId===world&&f?.contentWindow?.__homebrainNativeViewer?.readySent;},current.world_id,{timeout:180000});
 current=await state();assert.equal(current.owner,null);assert(current.paused);assert.equal(current.world.time_s,0);report.passive_room_after_view_ready=compact(current);
 await page.getByRole('button',{name:'Take robot control',exact:true}).click();current=await waitState(s=>!!s.owner);assert(current.paused);owner=current.owner;
 report.room_scene={name,before_world_id:before.world_id,initial:compact(current),manifest:current.world.model.room};
 await page.screenshot({path:out+'/my-room-before-recording.png',timeout:60000});
}
