"""Optional jog capabilities must not own native Physical Leader availability."""
import asyncio
from copy import deepcopy
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import AsyncMock
import httpx
import pytest
from homebrain.native_adapters.control import Controls


@pytest.mark.parametrize('error',[OSError('optional unavailable'),ValueError('bad capabilities'),httpx.ReadTimeout('capability timeout')])
@pytest.mark.parametrize('entry_mode',[None,'leader'])
def test_leader_status_survives_optional_manual_failure_with_honest_empty_joints(error,entry_mode):
    status={'teleoperation':{'active':True,'input_mode':'leader'},'hardware_stop_generation':17}
    native=SimpleNamespace(request=AsyncMock(side_effect=[deepcopy(status),error]))
    controls=Controls.__new__(Controls)
    controls.lab=SimpleNamespace(native=native)
    socket=SimpleNamespace(send_json=AsyncMock())
    session={'robot_id':'so101','project_state':{'input_mode':'leader'}}
    entry={'input_mode':entry_mode} if entry_mode else {}
    asyncio.run(controls.so101_status(socket,session,entry))
    sent=socket.send_json.call_args.args[0]
    assert sent['kind']=='native_status' and sent['data']['teleoperation']==status['teleoperation']
    assert sent['data']['hardware_stop_generation']==17
    assert sent['data']['manual']=={'available':False,'joints':[],'error':str(error)}
    assert [call.args[1] for call in native.request.call_args_list]==['/api/lab/status','/api/lab/manual/capabilities']


@pytest.mark.parametrize('stage',['main_status','manual_entry','manual_session','programming_error'])
def test_required_status_and_manual_failures_still_propagate(stage):
    error=RuntimeError('unexpected implementation error') if stage=='programming_error' else OSError('native unavailable')
    effects=[error] if stage=='main_status' else [{'teleoperation':{'active':True}},error]
    controls=Controls.__new__(Controls)
    controls.lab=SimpleNamespace(native=SimpleNamespace(request=AsyncMock(side_effect=effects)))
    socket=SimpleNamespace(send_json=AsyncMock())
    session={'robot_id':'so101','project_state':{'input_mode':'manual' if stage=='manual_session' else 'leader'}}
    entry={'input_mode':'manual'} if stage=='manual_entry' else {}
    with pytest.raises(type(error),match=str(error)):
        asyncio.run(controls.so101_status(socket,session,entry))
    socket.send_json.assert_not_called()


SCRIPT = r"""
const assert=require('node:assert/strict'),fs=require('node:fs');
const ts=require('./frontend/node_modules/typescript');
const file='frontend/src/features/Workspace.tsx';
const source=ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
const text=source.statements.find(node=>node.name?.text==='projectControlReason').getText(source);
const compiled=ts.transpileModule(text,{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
const reason=new Function(compiled+';return projectControlReason;')();
const session={robot_id:'so101',project_state:{input_mode:'leader',input_mode_bound:true,operator:{task_kind:'component_pilot'}},readiness:{native_stop_generation:7}};
const control={connected:true,ready:()=>true,native:{manual:{available:false,joints:[],error:'optional unavailable'}}};
assert.equal(reason(session,control,'leader'),null);
assert.match(reason(session,control,'manual'),/joint capabilities/);
assert.match(reason(session,{...control,connected:false},'leader'),/focused/);
assert.match(reason({...session,readiness:{}},control,'leader'),/STOP generation/);
assert.match(reason({...session,project_state:{...session.project_state,input_mode_bound:false}},control,'leader'),/Prepare/);
assert.equal(reason(session,{...control,native:{manual:{joints:[{name:'elbow_flex'}]}}},'manual'),null);
console.log('PASS actual frontend leader/manual capability separation with focus and generation retained');
"""


def test_actual_frontend_leader_does_not_require_manual_joint_capabilities():
    result=subprocess.run(['node','-e',SCRIPT],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
