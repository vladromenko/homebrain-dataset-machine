import fs from 'node:fs';
import assert from 'node:assert/strict';

export async function startSimMcap(context,page,state,out,data){
 await page.getByText('Sensor MCAP · simulation diagnostics',{exact:true}).click();
 await page.getByLabel('Sensor recording actor').selectOption('codex_agent');
 await page.getByLabel('Sensor recording duration').selectOption('15');
 const [response]=await Promise.all([page.waitForResponse(r=>r.request().method()==='POST'&&new URL(r.url()).pathname==='/api/lab/v1/observation-capture'),page.getByRole('button',{name:'Record sensors',exact:true}).click()]);
 const receipt=await response.json();assert(response.ok(),JSON.stringify(receipt));assert.equal(receipt.status,'accepted',JSON.stringify(receipt));
 assert.equal(receipt.actor,'codex_agent');assert.deepEqual(receipt.simulation,{kind:'shared',world_id:state.world_id,timeline_id:state.timeline_id});
 const id=receipt.native.id;assert.match(id,/^[a-f0-9]{32}$/);
 fs.writeFileSync(out+'/sim-mcap-start.json',JSON.stringify(receipt,null,2));
 await page.waitForTimeout(3500);
 return {id,receipt,folder:data+'/fleet-captures/'+id};
}

export async function finishSimMcap(context,page,capture,out,reason='bounded_duration_finished'){
 const read=()=>JSON.parse(fs.readFileSync(capture.folder+'/manifest.json','utf8'));
 let manifest=read(),until=Date.now()+120000;
 while(['preparing','recording'].includes(manifest.phase)&&Date.now()<until){await page.waitForTimeout(500);manifest=read();}
 fs.writeFileSync(out+'/sim-mcap-manifest.json',JSON.stringify(manifest,null,2));
 fs.copyFileSync(capture.folder+'/capture.log',out+'/sim-mcap-capture.log');
 assert.equal(manifest.phase,'complete',JSON.stringify({error:manifest.error,log:fs.readFileSync(capture.folder+'/capture.log','utf8')}));
 assert(manifest.readback.passed);assert.equal(manifest.domain,'SIM');assert.equal(manifest.capture_class,'TECHNICAL');assert.equal(manifest.recording_actor,'codex_agent');
 assert.equal(manifest.training_eligible,false);assert.equal(manifest.use_sim_time,true);assert.equal(manifest.motion_commands_sent,0);assert.deepEqual(manifest.physical_actuators,[]);
 assert.equal(Object.keys(manifest.readback.counts).length,25);assert.equal(manifest.termination_reason,reason);
 const group=manifest.sim_observation_context.initial_native_state.native_recording.group_episode_id;assert.match(group,/^[a-f0-9]{32}$/);
 assert(manifest.native_recording_contexts.some(value=>value.active&&value.group_episode_id===group),'MCAP did not observe the current native camera recording');
 await page.getByText('Native save: complete.',{exact:true}).waitFor({timeout:15000});
 assert(await page.getByRole('button',{name:'New capture',exact:true}).isEnabled());
 const catalog=await(await context.request.get('http://127.0.0.1:8090/api/lab/v1/replays')).json();
 const row=catalog.captures.find(value=>value.id===capture.id);assert.equal(row.phase,'complete');assert.equal(row.domain,'SIM');
 return {id:capture.id,manifest,catalog:row,source:out+'/sim-mcap-manifest.json',actual_ui_authoritative_save:true};
}
