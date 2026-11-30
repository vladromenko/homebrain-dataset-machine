import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {randomUUID} from 'node:crypto';
import ts from 'typescript';

function controller(kind='individual') {
  const calls=[],exports={};
  const api=(path,body)=>new Promise((resolve,reject)=>calls.push({path,body,resolve,reject}));
  const source=fs.readFileSync(new URL('../src/features/useSimulation.ts',import.meta.url),'utf8')+'\nexport {SimulationControl};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
  vm.runInNewContext(compiled,{exports,crypto:{randomUUID},document:{hidden:false,hasFocus:()=>true},require:name=>name==='react'?{}:{api,lab:'/api/lab/v1'}});
  const value=new exports.SimulationControl('so101',kind);value.active=true;value.owned=true;
  value.closed=false;value.isViewerReady=()=>false;value.viewerReady=async()=>value.state?.world_id;
  value.state={owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:10};
  value.target.current=[1,0,0,0,0,0];value.holding.current=true;
  return {value,calls};
}

test('late rejected input after release cannot discard the correct current owner',async()=>{
  const {value,calls}=controller(),pending=value.poll(),neutral=value.neutral();
  calls[1].resolve({owner:value.owner,input_epoch:'after-release',snapshot_monotonic_ns:20});await neutral;
  calls[0].reject(Error('Obsolete input ownership'));await pending;
  assert(value.owned);assert.equal(value.state.input_epoch,'after-release');assert.equal(value.holding.current,false);
});

test('late successful input response cannot resurrect old target ownership',async()=>{
  const {value,calls}=controller(),pending=value.poll(),neutral=value.neutral();
  calls[1].resolve({owner:value.owner,input_epoch:'after-release',snapshot_monotonic_ns:20});await neutral;
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:30});await pending;
  assert.equal(value.state.input_epoch,'after-release');assert.equal(value.target.current,null);
});

test('a failure in the current input generation remains a real failure',async()=>{
  const {value,calls}=controller(),pending=value.poll();calls[0].reject(Error('Native owner lost'));
  await assert.rejects(pending,/Native owner lost/);
});

test('neutral rejected after STOP does not report a spurious controller failure',async()=>{
  const {value,calls}=controller(),errors=[];value.fail=error=>errors.push(error);
  const neutral=value.neutral();value.stop();calls[0].reject(Error('Owner already released'));await neutral;
  assert(!value.owned);assert.equal(errors.length,0);calls[1].resolve({owner:null});
});

test('a delayed read cannot reopen a closed simulation',async()=>{
  const {value,calls}=controller();value.owned=false;let shown=false;value.show=()=>{shown=true;};
  const pending=value.poll();value.closed=true;calls[0].resolve({owner:null,snapshot_monotonic_ns:30});await pending;
  assert.equal(shown,false);
});

test('an old heartbeat failure cannot release a freshly reclaimed controller',async()=>{
  const {value,calls}=controller();value.holding.current=false;
  const pending=value.poll();value.clear();value.state={...value.state,input_epoch:'fresh-claim'};
  calls[0].reject(Error('Old lease expired'));await pending;assert(value.owned);
});

for(const kind of ['individual','shared'])test(`${kind}: expired native ownership is read before an obsolete heartbeat can be sent`,async()=>{
  const {value,calls}=controller(kind);value.holding.current=false;value.target.current=null;
  const pending=value.poll();assert.equal(calls[0].body,undefined);
  calls[0].resolve({owner:null,input_epoch:'native-owner-expired',snapshot_monotonic_ns:20,paused:true,stop_reason:'operator_heartbeat_expired'});
  await pending;assert.equal(calls.length,1);assert(!value.owned);assert.equal(value.target.current,null);
});

test('a fresh same-owner read keeps the writer and sends only its heartbeat',async()=>{
  const {value,calls}=controller();value.holding.current=false;value.target.current=null;
  const pending=value.poll();calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:20,recording:true});
  await new Promise(resolve=>setImmediate(resolve));assert.equal(calls[1].body.command,'heartbeat');
  calls[1].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:30,recording:true});await pending;
  assert(value.owned);assert(value.state.recording);assert.equal(value.target.current,null);
});

test('STOP during the fresh heartbeat read prevents any later keepalive or reactivation',async()=>{
  const {value,calls}=controller();value.holding.current=false;
  const pending=value.poll(),stopped=value.command('pause');
  calls[1].resolve({owner:null,input_epoch:'native-stopped',snapshot_monotonic_ns:30,paused:true});await stopped;
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:20});await pending;
  assert.equal(calls.length,2);assert.equal(calls[1].body.command,'release');assert(!value.owned);assert(value.state.paused);
});

test('a native hold epoch update clears obsolete targets without dropping the same recording owner',async()=>{
  const {value,calls}=controller('shared');value.holding.current=false;
  const pending=value.poll();calls[0].resolve({owner:value.owner,input_epoch:'native-hold',snapshot_monotonic_ns:20,recording:true});await pending;
  assert.equal(calls.length,1);assert(value.owned);assert(value.state.recording);assert.equal(value.target.current,null);
});

test('an unopened viewer does not repeatedly query an absent native process',async()=>{
  const {value,calls}=controller(),fresh=new value.constructor('tank','individual');fresh.active=true;
  assert(fresh.closed);await fresh.poll();await fresh.poll();assert.equal(calls.length,0);
});

function inputControls() {
  const handlers={},exports={},keys={current:new Set()};
  const source=fs.readFileSync(new URL('../src/features/SimulationInput.tsx',import.meta.url),'utf8')+'\nexport {installInput};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const doc={hidden:false,activeElement:null,querySelector:()=>null,addEventListener:(name,fn)=>{handlers[name]=fn;},removeEventListener:()=>{}};
  vm.runInNewContext(compiled,{exports,require:()=>({}),document:doc,window:{addEventListener:()=>{},removeEventListener:()=>{}},setInterval:()=>1,clearInterval:()=>{},MutationObserver:class{observe(){}disconnect(){}}});
  const sim={owned:true,neutralCount:0,neutral:()=>{sim.neutralCount++;},command:name=>{if(name==='pause')sim.owned=false;}},live={current:{sim,robot:'tank',joint:0}};
  const cleanup=exports.installInput(live,keys,()=>{});
  const event=(code,repeat=false)=>({code,repeat,preventDefault:()=>{}});
  return {handlers,keys,sim,cleanup,event,doc};
}

test('OS key repeat after STOP and a new claim cannot resume a held direction',()=>{
  const {handlers,keys,sim,cleanup,event}=inputControls();
  handlers.keydown(event('KeyW'));assert(keys.current.has('KeyW'));
  handlers.keydown(event('Escape'));assert(!sim.owned);assert.equal(keys.current.size,0);
  sim.owned=true;handlers.keydown(event('KeyW',true));assert.equal(keys.current.size,0);
  handlers.keyup(event('KeyW'));handlers.keydown(event('KeyW'));assert(keys.current.has('KeyW'));cleanup();
});

test('closing a world fences polling before its native process exits',async()=>{
  const {value,calls}=controller(),closing=value.command('close');
  assert(value.closed);assert(!value.owned);await value.poll();assert.equal(calls.length,1);
  calls[0].resolve({closed:true});await closing;assert.equal(value.state,null);
});

test('the repair message names the visible common-interface control',async()=>{
  const {value,calls}=controller(),errors=[];value.fail=message=>errors.push(message);
  const pending=value.command('reset');calls[0].reject(Error('Native: Управление остановлено. Нажмите «Двигать модель»'));
  await pending;assert(errors.at(-1).includes('Take robot control'));assert(!errors.at(-1).includes('Двигать модель'));
});

test('the viewer disconnects before awaiting native shutdown acknowledgement',async()=>{
  const {value,calls}=controller(),shown=[];value.show=state=>shown.push(state);
  const closing=value.command('close');assert(shown[0].viewer_closing);assert(value.state);
  calls[0].resolve({closed:true});await closing;assert.equal(shown.at(-1),null);
});

test('failed close retains an inspect action without reopening the old viewer',async()=>{
  const {value,calls}=controller(),shown=[];value.show=state=>shown.push(state);
  const closing=value.command('close');calls[0].reject(Error('Another owner has this simulator'));
  await closing;assert(shown.at(-1).viewer_closed);assert(!value.owned);assert(value.closed);
});

test('STOP prevents further local targets before native acknowledgement arrives',async()=>{
  const {value,calls}=controller(),stopping=value.command('pause');
  assert(!value.owned);assert(!value.holding.current);assert.equal(value.target.current,null);
  calls[0].resolve({owner:null,paused:true,input_epoch:'stopped',snapshot_monotonic_ns:30});await stopping;
  assert.equal(value.state.owner,null);
});

function focusControls() {
  const handlers={},exports={},calls={clear:0,neutral:0,stop:0};let timer,mutation,focused=true,blocked=false;
  const source=fs.readFileSync(new URL('../src/features/useSimulation.ts',import.meta.url),'utf8')+'\nexport {installSimulationFocus};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
  const doc={hidden:false,body:{},hasFocus:()=>focused,activeElement:{closest:()=>blocked},querySelector:()=>null,
    addEventListener:(name,fn)=>{handlers[name]=fn;},removeEventListener:()=>{}};
  const win={addEventListener:(name,fn)=>{handlers[name]=fn;},removeEventListener:()=>{}};
  vm.runInNewContext(compiled,{exports,require:()=>({}),document:doc,window:win,
    setTimeout:fn=>{timer=fn;return 1;},clearTimeout:()=>{timer=null;},
    MutationObserver:class{constructor(fn){mutation=fn;}observe(){}disconnect(){}}});
  const cleanup=exports.installSimulationFocus(Object.fromEntries(Object.keys(calls).map(name=>[name,()=>{calls[name]++;}])));
  return {calls,handlers,doc,cleanup,mutation:()=>mutation(),flush:()=>timer?.(),
    focus:value=>{focused=value;},block:value=>{blocked=value;}};
}

test('native camera focus clears held input while retaining the simulation writer owner',()=>{
  const f=focusControls();f.handlers.blur();assert.equal(f.calls.clear,1);f.flush();
  assert.equal(f.calls.neutral,1);assert.equal(f.calls.stop,0);f.cleanup();
});

test('leaving the browser still releases the simulation owner',()=>{
  const f=focusControls();f.focus(false);f.handlers.blur();f.flush();
  assert.equal(f.calls.stop,1);assert.equal(f.calls.neutral,0);f.cleanup();
});

test('chat and dialog DOM updates neutralize once per focus transition without ending capture',()=>{
  const f=focusControls();f.block(true);f.handlers.focusin();f.mutation();f.mutation();
  assert.equal(f.calls.neutral,1);assert.equal(f.calls.stop,0);
  f.block(false);f.handlers.focusin();f.block(true);f.mutation();assert.equal(f.calls.neutral,2);f.cleanup();
});

test('hidden pages stop even if their DOM still reports focus',()=>{
  const f=focusControls();f.doc.hidden=true;f.handlers.visibilitychange();assert.equal(f.calls.stop,1);f.cleanup();
});

test('typing focus clears keyboard holds before focus can return to a robot button',()=>{
  const f=inputControls();f.handlers.keydown(f.event('KeyW'));assert(f.keys.current.size);
  f.doc.activeElement={closest:()=>true};f.handlers.focusin();assert.equal(f.keys.current.size,0);f.cleanup();
});


async function prepareStart(value,calls) {
  const pending=value.command('start');calls[0].resolve({input_epoch:'opened',world_id:'world-open'});await new Promise(setImmediate);
  value.accept({owner:null,interaction_mode:'bounded_task_v1',snapshot_monotonic_ns:20});
  calls[1].resolve({owner:value.owner});await new Promise(setImmediate);calls[2].resolve({owner:value.owner});await new Promise(setImmediate);
  const prepared={owner:null,world_id:'world-ready',input_epoch:'prepared',view_preparation_id:value.owner+':'+value.startRequest,
    view_preparation_owner:value.owner,interaction_mode:'playground_v1',snapshot_monotonic_ns:30};
  calls[3].resolve(prepared);await new Promise(setImmediate);return {pending,prepared};
}

test('startup retains the chosen mode and claims only after the native view is ready',async()=>{
  const {value,calls}=controller();value.interactionMode='playground_v1';const {pending,prepared}=await prepareStart(value,calls);
  assert.equal(calls[3].body.arguments.interaction_mode,'playground_v1');assert.equal(calls[3].body.arguments.view_only,true);
  calls[4].resolve({...prepared,snapshot_monotonic_ns:40});await new Promise(setImmediate);
  assert.equal(calls[5].body.arguments.expected_view_id,prepared.view_preparation_id);
  calls[5].resolve({...prepared,owner:value.owner,input_epoch:'fresh-control',snapshot_monotonic_ns:50});assert.equal(await pending,true);
  assert.equal(value.interactionMode,'playground_v1');assert.equal(value.holding.current,false);assert(value.owned);
});



test('shared neutral retains ownership and uses the native hold rather than whole-world STOP',async()=>{
  const {value,calls}=controller('shared'),pending=value.neutral();
  assert.equal(calls[0].body.command,'neutral');assert(value.owned);assert.equal(value.holding.current,false);
  calls[0].resolve({owner:value.owner,input_epoch:'shared-held-cleared',snapshot_monotonic_ns:20});await pending;
  assert(value.owned);assert.equal(value.state.input_epoch,'shared-held-cleared');
});

test('shared keyboard targets use ownership epochs and fresh native snapshots',async()=>{
  const {value,calls}=controller('shared'),pending=value.poll();
  assert.equal(calls[0].body,undefined);
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:20});await new Promise(setImmediate);
  assert.equal(calls[1].body.command,'input');assert.equal(calls[1].body.arguments.input_epoch,'before-release');
  assert.equal(calls[1].body.arguments.snapshot_monotonic_ns,20);
  calls[1].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:30});await pending;
});

test('failed close reports failure so a world switch retains its current native owner context',async()=>{
  const {value,calls}=controller(),pending=value.command('close');calls[0].reject(Error('Native close unacknowledged'));
  assert.equal(await pending,false);assert(value.closed);
});


test('an old unowned GET failure cannot release a newly claimed controller',async()=>{
  const {value,calls}=controller();value.owned=false;const pending=value.poll();value.clear();value.owned=true;
  calls[0].reject(Error('Old process unavailable'));await pending;assert(value.owned);
});

test('long model loading holds no input and waits for the native renderer before fresh claim',async()=>{
  const {value,calls}=controller();let ready;value.viewerReady=()=>new Promise(resolve=>{ready=resolve;});
  const {pending,prepared}=await prepareStart(value,calls);assert.equal(calls.length,4);assert(!value.owned);assert.equal(value.target.current,null);
  ready('world-ready');await new Promise(setImmediate);calls[4].resolve({...prepared,snapshot_monotonic_ns:40});await new Promise(setImmediate);
  calls[5].resolve({...prepared,owner:value.owner,input_epoch:'fresh-after-render',snapshot_monotonic_ns:50});assert.equal(await pending,true);
  assert(value.owned);assert.equal(value.holding.current,false);
});

test('STOP during model loading cancels the pending fresh claim and releases passive preparation',async()=>{
  const {value,calls}=controller();let ready;value.viewerReady=()=>new Promise(resolve=>{ready=resolve;});
  const {pending}=await prepareStart(value,calls);value.stop();ready('world-ready');await new Promise(setImmediate);
  assert.equal(await pending,false);assert(!value.owned);assert.equal(calls.filter(row=>row.body?.command==='claim').length,1);
  assert(calls.some(row=>row.body?.command==='release'));for(const call of calls.filter(row=>row.body?.command==='release'))call.resolve({owner:null});
});

function targetControl(robot,count,layout) {
  const exports={};
  const source=fs.readFileSync(new URL('../src/features/SimulationInput.tsx',import.meta.url),'utf8')+'\nexport {targetFor,activeChannelsFor};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  vm.runInNewContext(compiled,{exports,require:()=>({})});
  const observation=count===9?[.04,-.02,.01,90,130,2,25,90,40]:[90,130,2,25,90,50];
  const low=count===9?[-.3,-.25,-.8,0,0,0,-90,0,30]:[0,0,0,-90,0,0];
  const high=count===9?[.3,.25,.8,180,180,180,90,270,125]:[180,180,180,90,270,100];
  const sim={target:{current:null},state:{observation,limits:[low,high],control_schema:{channels:Array.from({length:count},(_,i)=>'channel'+i),layout}}};
  const control={robot,joint:0,sim};
  return {control,run:keys=>exports.targetFor(control,new Set(keys)),mask:keys=>exports.activeChannelsFor(control,new Set(keys))};
}

const mobileLayout={kind:'mobile_arm_v1',base_channels:[0,1,2],arm_channels:[3,4,5,6,7,8],gripper_channel:8,gripper_open_sign:-1};

test('mobile and arm keys map to nine distinct native channels with the same bounded speeds',()=>{
  const {run}=targetControl('rosmaster',9,mobileLayout);
  assert.deepEqual([...run(['KeyW','KeyQ','KeyA','Equal','BracketLeft'])],[.1,.1,.2,90.2,130,2,25,90,41]);
  assert.deepEqual([...run(['KeyS','KeyE','KeyD','Minus','BracketRight'])],[-.1,-.1,-.2,89.8,130,2,25,90,39]);
});

test('arm-only input on a mobile robot commands zero base velocity despite measured coasting',()=>{
  const {run}=targetControl('rosmaster',9,mobileLayout);
  const target=run(['Equal']);assert.deepEqual([...target.slice(0,3)],[0,0,0]);assert.equal(target[3],90.2);
});

test('native ROSMASTER and SO101 gripper labels use their respective opening directions',()=>{
  const ros=targetControl('rosmaster',6),so=targetControl('so101',6);
  assert.equal(ros.run(['BracketLeft'])[5],51);assert.equal(ros.run(['BracketRight'])[5],49);
  assert.equal(so.run(['BracketLeft'])[5],49);assert.equal(so.run(['BracketRight'])[5],51);
});

test('an unfollowed mobile-arm target cannot accumulate beyond the existing two-degree tracking bound',()=>{
  const {control,run}=targetControl('rosmaster',9,mobileLayout);
  for(let tick=0;tick<100;tick++)control.sim.target.current=run(['Equal','BracketLeft']);
  assert.equal(control.sim.target.current[3],92);assert.equal(control.sim.target.current[8],42);
  assert.equal(control.sim.state.observation[3],90);assert.equal(control.sim.state.observation[8],40);
});

test('releasing either combined key clears all held input before another controller tick',()=>{
  const {handlers,keys,sim,event,cleanup}=inputControls();
  handlers.keydown(event('KeyW'));handlers.keydown(event('Equal'));assert.equal(keys.current.size,2);
  handlers.keyup(event('Equal'));assert.equal(keys.current.size,0);assert.equal(sim.neutralCount,1);cleanup();
});

test('base-only input retains native latched arm goals when measured pose has settled under load',()=>{
  const {control,run,mask}=targetControl('rosmaster',9,mobileLayout);
  control.sim.state.target=[0,0,0,90,130,2,25,90,40];control.sim.state.observation[4]=129.75;
  assert.equal(run(['KeyW'])[4],130);assert.deepEqual([...mask(['KeyW'])],[0]);
  assert.deepEqual([...mask(['Equal','BracketLeft','KeyW'])],[0,3,8]);
});

test('active channels travel with the protected input and are cleared by a release generation',async()=>{
  const {value,calls}=controller();value.inputChannels.current=[0,3];const pending=value.poll();
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:20});await new Promise(setImmediate);
  assert.deepEqual(calls[1].body.arguments.active_channels,[0,3]);value.clear();
  calls[1].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:30});await pending;
  assert.equal(value.inputChannels.current,null);assert.equal(value.target.current,null);
});

test('STOP during the issue-time state refresh cannot send a delayed target',async()=>{
  const {value,calls}=controller(),pending=value.poll();value.stop();
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:40});await pending;
  assert.equal(calls.length,2);assert.equal(calls[1].body.command,'release');assert(!value.owned);
  calls[1].resolve({owner:null});
});

test('a native input expiry clears held input while retaining the recording owner',async()=>{
  const {value,calls}=controller(),pending=value.poll();
  calls[0].resolve({owner:value.owner,input_epoch:'native-expired',recording:true,snapshot_monotonic_ns:40});await pending;
  assert.equal(calls.length,1);assert(value.owned);assert(value.state.recording);
  assert.equal(value.target.current,null);assert.equal(value.holding.current,false);
});

test('the issue-time measurement applies the same two-degree bound before posting a target',async()=>{
  const {value,calls}=controller(),pending=value.poll();
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:40,
    observation:[10,0,0,0,0,0],limits:[[-100,-100,-100,-100,-100,-100],[100,100,100,100,100,100]]});
  await new Promise(setImmediate);assert.equal(calls[1].body.arguments.target[0],8);
  calls[1].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:50});await pending;
});


async function rejectedExpiredInput(value,calls) {
  const pending=value.poll();
  calls[0].resolve({owner:value.owner,input_epoch:'before-release',snapshot_monotonic_ns:20});await new Promise(setImmediate);
  calls[1].reject(Error('Obsolete input ownership; press a control again'));await new Promise(setImmediate);
  return {pending};
}

test('input expiry racing a submitted command clears targets without dropping its recording owner',async()=>{
  const {value,calls}=controller(),errors=[];value.fail=message=>errors.push(message);
  const {pending}=await rejectedExpiredInput(value,calls);
  calls[2].resolve({owner:value.owner,input_epoch:'native-expired',snapshot_monotonic_ns:40,
    input_receipt:{reason:'input_expired'},recording:true});await pending;
  assert(value.owned);assert(value.state.recording);assert(!value.holding.current);assert.equal(value.target.current,null);
  assert.equal(calls.length,3);assert(errors[0].includes('expired'));assert(!calls.some(call=>call.body?.command==='release'));
});

test('an actual owner change is not treated as a recoverable held-input expiry',async()=>{
  const {value,calls}=controller(),{pending}=await rejectedExpiredInput(value,calls);
  calls[2].resolve({owner:'different-page',input_epoch:'different-owner',snapshot_monotonic_ns:40,
    input_receipt:{reason:'input_expired'}});await assert.rejects(pending,/Obsolete input ownership/);
});

test('STOP while reconciling input expiry cannot restore the old writer or targets',async()=>{
  const {value,calls}=controller(),{pending}=await rejectedExpiredInput(value,calls);value.stop();
  calls[2].resolve({owner:value.owner,input_epoch:'native-expired',snapshot_monotonic_ns:40,
    input_receipt:{reason:'input_expired'},recording:true});await pending;
  assert(!value.owned);assert.equal(value.target.current,null);assert.equal(value.state.input_epoch,'before-release');
  calls[3].resolve({owner:null});
});

async function queued() {await new Promise(resolve=>setImmediate(resolve));}
async function preparedSceneRequest(value,calls) {
  const pending=value.command('scene',{scene:'my-room-baseline'});
  calls[0].resolve({owner:value.owner,input_epoch:'neutral-scene',snapshot_monotonic_ns:20});await queued();
  assert.equal(calls[1].body,undefined);
  calls[1].resolve({owner:value.owner,input_epoch:'neutral-scene',snapshot_monotonic_ns:30});await queued();
  assert.equal(calls[2].body.command,'scene');return {pending};
}

test('scene replacement uses the existing passive view preparation without holding motion ownership',async()=>{
  const {value,calls}=controller('shared'),{pending}=await preparedSceneRequest(value,calls);
  const args=calls[2].body.arguments;assert(args.view_only);assert.equal(args.expected_input_epoch,'neutral-scene');
  assert(!value.owned);assert(value.starting);
  calls[2].resolve({owner:null,input_epoch:'scene-ready',snapshot_monotonic_ns:40,paused:true,view_preparation_id:args.view_preparation_id,view_preparation_owner:value.owner});await pending;
  assert(!value.owned);assert(!value.starting);assert(value.state.paused);
  const read=value.poll();assert.equal(calls[3].body,undefined);calls[3].resolve({...value.state,snapshot_monotonic_ns:50});await read;
  assert.equal(calls.length,4);value.stop();assert.equal(calls[4].body.command,'release');
});

test('STOP cancels a pending scene preparation and ignores its late response',async()=>{
  const {value,calls}=controller('shared'),{pending}=await preparedSceneRequest(value,calls),stopped=value.command('pause');
  calls[3].resolve({owner:null,input_epoch:'stopped-scene',snapshot_monotonic_ns:40,paused:true});await stopped;
  calls[2].resolve({owner:null,input_epoch:'late-scene',snapshot_monotonic_ns:50,paused:true,view_preparation_owner:value.owner});
  assert.equal(await pending,false);assert.equal(value.state.input_epoch,'stopped-scene');assert(!value.owned);assert(!value.starting);
  assert.equal(calls.length,4);assert(!calls.some(call=>call.body?.command==='input'));
});

test('scene preparation cannot proceed after its fresh owner read reports native expiry',async()=>{
  const {value,calls}=controller('shared'),pending=value.command('scene',{scene:'my-room-baseline'});
  calls[0].resolve({owner:value.owner,input_epoch:'neutral-scene',snapshot_monotonic_ns:20});await queued();
  calls[1].resolve({owner:null,input_epoch:'expired-scene',snapshot_monotonic_ns:30,paused:true});
  assert.equal(await pending,false);assert.equal(calls.length,2);assert(!value.owned);
});

test('explicit Take robot control consumes the same pages prepared scene identity',async()=>{
  const {value,calls}=controller('shared');value.isViewerReady=()=>true;
  value.state={...value.state,world_id:'room-world',selected:'tank'};
  const pending=value.command('start');calls[0].resolve({owner:null,input_epoch:'prepared-room',world_id:'room-world',view_preparation_id:'room-view',view_preparation_owner:value.owner});await queued();
  assert.equal(calls[1].body.arguments.expected_view_id,'room-view');
  calls[1].resolve({owner:value.owner,input_epoch:'claimed-room'});await queued();
  calls[2].resolve({owner:value.owner,input_epoch:'neutral-room'});await queued();
  assert.equal(calls[3].body.arguments.agent,'tank','Reclaim must retain the selected robot in the same shared world');
  calls[3].resolve({owner:value.owner,input_epoch:'selected-room',world_id:'room-world',snapshot_monotonic_ns:40,paused:true});await queued();
  assert.equal(calls[4].body,undefined);calls[4].resolve({owner:value.owner,input_epoch:'selected-room',world_id:'room-world',snapshot_monotonic_ns:50,paused:true});await queued();
  calls[5].resolve({owner:value.owner,input_epoch:'selected-room',world_id:'room-world',snapshot_monotonic_ns:60,paused:true});
  assert(await pending);assert(value.owned);assert(value.state.paused);assert(!value.starting);assert.equal(value.target.current,null);
});
