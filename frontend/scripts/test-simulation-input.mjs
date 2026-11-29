import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {randomUUID} from 'node:crypto';
import ts from 'typescript';

function controller() {
  const calls=[],exports={};
  const api=(path,body)=>new Promise((resolve,reject)=>calls.push({path,body,resolve,reject}));
  const source=fs.readFileSync(new URL('../src/features/useSimulation.ts',import.meta.url),'utf8')+'\nexport {SimulationControl};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
  vm.runInNewContext(compiled,{exports,crypto:{randomUUID},require:name=>name==='react'?{}:{api,lab:'/api/lab/v1'}});
  const value=new exports.SimulationControl('so101','individual');value.active=true;value.owned=true;
  value.closed=false;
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

test('an unopened viewer does not repeatedly query an absent native process',async()=>{
  const {value,calls}=controller(),fresh=new value.constructor('tank','individual');fresh.active=true;
  assert(fresh.closed);await fresh.poll();await fresh.poll();assert.equal(calls.length,0);
});

function inputControls() {
  const handlers={},exports={},keys={current:new Set()};
  const source=fs.readFileSync(new URL('../src/features/SimulationInput.tsx',import.meta.url),'utf8')+'\nexport {installInput};';
  const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
  const doc={hidden:false,activeElement:null,querySelector:()=>null,addEventListener:(name,fn)=>{handlers[name]=fn;},removeEventListener:()=>{}};
  vm.runInNewContext(compiled,{exports,require:()=>({}),document:doc,window:{addEventListener:()=>{},removeEventListener:()=>{}},setInterval:()=>1,clearInterval:()=>{}});
  const sim={owned:true,neutral:()=>{},command:name=>{if(name==='pause')sim.owned=false;}},live={current:{sim,robot:'tank',joint:0}};
  const cleanup=exports.installInput(live,keys,()=>{});
  const event=(code,repeat=false)=>({code,repeat,preventDefault:()=>{}});
  return {handlers,keys,sim,cleanup,event};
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
