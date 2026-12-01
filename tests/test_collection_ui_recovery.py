"""Pure UI state regression checks; these are not deployed browser acceptance."""
from pathlib import Path
import subprocess


SCRIPT = r"""
const assert=require('node:assert/strict'),fs=require('node:fs');
const ts=require('./frontend/node_modules/typescript');
const recording='frontend/src/features/RecordingStatus.tsx';
const ast=ts.createSourceFile(recording,fs.readFileSync(recording,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
const helpers=ast.statements.filter(node=>['nativeSampleProgress','nativeSamplesRecent'].includes(node.name?.text));
const progress={};new Function('exports',ts.transpileModule(helpers.map(node=>node.getText(ast)).join('\n'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText)(progress);
let sample={identifier:'',count:0,lastProgressAt:null,confirmed:false};
sample=progress.nativeSampleProgress(sample,'episode1',8,true,100);
assert.equal(progress.nativeSamplesRecent(sample,'episode1',true,100),false);
sample=progress.nativeSampleProgress(sample,'episode1',9,true,500);
assert.equal(progress.nativeSamplesRecent(sample,'episode1',true,501),true);
sample=progress.nativeSampleProgress(sample,'episode1',9,true,3000);
assert.equal(progress.nativeSamplesRecent(sample,'episode1',true,4501),false);
assert.equal(sample.confirmed,true);
assert.equal(progress.nativeSamplesRecent(sample,'episode1',false,501),false);
assert.equal(progress.nativeSamplesRecent(sample,'episode1',true,499),false);
assert.equal(progress.nativeSampleProgress(sample,'episode1',2,true,5000).lastProgressAt,null);
assert.equal(progress.nativeSampleProgress(sample,'episode2',9,true,5000).confirmed,false);
const refs=[];let hook=0,now=1000,effects=[],calls=0,resumes=0;const errors=[];
const react={useRef:value=>{const index=hook++;return refs[index]||(refs[index]={current:value});},useEffect:callback=>effects.push(callback)};
global.location={search:'?project=smart-swarm&task=motor-train-g02-t01'};Date.now=()=>now;
const linked={};const compiled=ts.transpileModule(fs.readFileSync('frontend/src/app/useTaskLink.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
new Function('require','exports',compiled)(name=>{assert.equal(name,'react');return react;},linked);
const props={selected:{loaded:true,session:null},target:{loaded:true},overview:{native:{},sessions:[]},
 select:async()=>++calls>=3,resume:async()=>{resumes++;return true;},setError:value=>errors.push(value)};
async function render(value=props){hook=0;effects=[];linked.useTaskLink(value);effects.forEach(effect=>effect());await new Promise(resolve=>setImmediate(resolve));}
async function checkRecovery(){
 await render();assert.equal(calls,1);now=1500;await render();assert.equal(calls,1);
 now=3001;await render();assert.equal(calls,2);now=5002;await render();assert.equal(calls,3);
 now=8000;await render();assert.equal(calls,3);
 location.search='?project=smart-swarm&task=motor-train-g02-t02';
 const retained={project_id:'smart-swarm',task_id:'motor-train-g02-t02',session_id:'retained'};
 await render({...props,selected:{loaded:true,session:retained},overview:{native:{studio:{data:{recording:{active:true}}}},sessions:[]}});
 assert.equal(resumes,1);assert.equal(calls,3);
 location.search='?project=smart-swarm&task=motor-train-g02-t03';
 await render({...props,overview:{native:{studio:{data:{recording:{active:true}}}},sessions:[]}});
 assert.equal(calls,3);assert.equal(resumes,1);assert.match(errors.at(-1),/different linked task/);
}
checkRecovery().catch(error=>{console.error(error);process.exitCode=1;});
"""


def test_real_ui_progress_expires_and_safe_task_recovery_retries_without_actions():
    result = subprocess.run(['node', '-e', SCRIPT], cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr
