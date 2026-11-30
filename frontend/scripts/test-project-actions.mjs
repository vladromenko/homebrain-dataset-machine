import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

const exports={};
const source=fs.readFileSync(new URL('../src/features/projectActions.ts',import.meta.url),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS}}).outputText;
vm.runInNewContext(compiled,{exports});

function session(inputMode='leader') {
 return {pending_work:[],readiness:{native_control_active:false,native_control_owned:false},recording:{active:false,state:'idle'},
  project_state:{input_mode:inputMode,input_mode_qualification:{leader:{current:false},manual:{current:false}},
   operator:{task_kind:'component_pilot',recommended_action:{action:'start',blocked_reason:null}}}};
}

test('unqualified original leader can prepare raw capture while manual remains scientifically gated',()=>{
 assert.equal(exports.blocked(session(),'start',{},false),null);
 assert.match(exports.blocked(session('manual'),'start',{},false),/attended check/);
 assert.match(exports.blocked(session(),'start',{},false,'manual'),/attended check/);
});

test('raw leader still waits for pending operations and explicit native input ownership',()=>{
 const value=session();value.pending_work=[{operation_id:'native-pending'}];
 assert.match(exports.blocked(value,'start',{},false),/authoritative operation/);
 value.pending_work=[];
 assert.match(exports.blocked(value,'start_recording',{},false),/Enable native control/);
 value.readiness.native_control_active=true;
 assert.match(exports.blocked(value,'start_recording',{},false),/Another native owner/);
 value.readiness.native_control_owned=true;
 assert.equal(exports.blocked(value,'start_recording',{},false),null);
});

test('leader capture exception does not skip project blockers or synthesize attended confirmation',()=>{
 const value=session();value.project_state.operator.recommended_action.blocked_reason='Native resources unavailable';
 assert.equal(exports.blocked(value,'start',{},false),'Native resources unavailable');
 value.project_state.operator.recommended_action.blocked_reason=null;
 assert.match(exports.blocked(value,'confirm_attended_check',{},false),/Complete the attended check/);
 const argumentsValue=exports.argumentsFor('start',{},'', '',value,'leader');
 assert.equal(argumentsValue.input_mode,'leader');assert.equal(argumentsValue.framing_tracking_stop_confirmed,undefined);
 assert.equal(value.project_state.input_mode_qualification.leader.current,false);
});
