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
