"""Execute real frontend selection expressions; no browser or hardware claims."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = r"""
const assert=require('node:assert/strict'),fs=require('node:fs');
const ts=require('./frontend/node_modules/typescript');
const source=(name)=>ts.createSourceFile(name,fs.readFileSync(name,'utf8'),ts.ScriptTarget.Latest,true,name.endsWith('tsx')?ts.ScriptKind.TSX:ts.ScriptKind.TS);
const model=source('frontend/src/app/useOperatorModel.ts');
const hook=model.statements.find(node=>node.name?.text==='useOperatorModel');
const state=hook.body.statements.filter(node=>/\[(project,setProject|group,setGroup)\]/.test(node.getText(model))).map(node=>node.getText(model)).join('\n');
const initial=new Function('useState','taskLink',state+';return {project,group};');
assert.deepEqual(initial(value=>[typeof value==='function'?value():value,()=>{}],()=>({project:'smart-swarm',task:'component-pilot-2'})),{project:'smart-swarm',group:'motor_development'});
assert.deepEqual(initial(value=>[typeof value==='function'?value():value,()=>{}],()=>null),{project:'demonstrations',group:''});
const nav=source('frontend/src/app/Navigation.tsx');
const text=name=>nav.statements.find(node=>node.name?.text===name).getText(nav);
const compiled=ts.transpileModule(text('ProjectCards')+'\n'+text('TaskNavigation'),{compilerOptions:{jsx:ts.JsxEmit.React,module:ts.ModuleKind.CommonJS}}).outputText;
const React={createElement:(type,props,...children)=>({type,props:props||{},children:children.flat()})};
const {ProjectCards,TaskNavigation}=new Function('React','Zap','Boxes','Button',compiled+';return {ProjectCards,TaskNavigation};')(React,'Zap','Boxes','Button');
const projects=[{project_id:'smart-swarm',robot_ids:['so101'],task_groups:[{id:'motor_development',title:'motor development'},{id:'component_pilot',title:'component pilot'},{id:'station_setup',title:'station setup'}]},{project_id:'demonstrations',robot_ids:['so101']}];
let project='smart-swarm',group='station_setup';
const props={overview:{projects},project,setProject:value=>project=value,setGroup:value=>group=value};
const buttons=ProjectCards(props).children;
buttons[0].props.onClick();assert.equal(group,'motor_development');assert.equal(project,'smart-swarm');
buttons[1].props.onClick();assert.equal(group,'');assert.equal(project,'demonstrations');
const navigation=TaskNavigation({...props,project:'smart-swarm',group:'motor_development',tasks:{offset:0,tasks:[],total:4,setOffset:()=>{}}});
const select=navigation.children.find(node=>node.type==='select');
assert(select.children.some(node=>node.props.value==='station_setup'));
select.props.onChange({target:{value:'station_setup'}});assert.equal(group,'station_setup');
console.log('PASS real frontend initial/deep-link/project-repeat selection and explicit station group');
"""


def test_actual_frontend_project_defaults_and_station_override():
    result = subprocess.run(['node', '-e', SCRIPT], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
