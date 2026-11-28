import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
const server=await createServer({root,server:{middlewareMode:true}});
try {
 const {RobotControl}=await server.ssrLoadModule('/src/features/RobotControl.tsx');
 const base={robot:'so101',session:null,retain(){},actions:{busy:false,act(){}},openTask(){},control:{connected:false,send(){},clear(){},clearInputs(){},ready(){return null;},screenKey(){}},onControlView(){}};
 const empty=renderToStaticMarkup(React.createElement(RobotControl,base));
 if(!empty.includes('Start control')||!empty.includes('physical leader arm'))throw Error('No clear start action and input instruction');
 const session={session_id:'fixture',project_id:'demonstrations',robot_id:'so101',state:'selected',revision:0,readiness:{native_stop_generation:7},project_state:{},permitted_actions:['prepare_session'],recording:{},pending_work:[],blockers:[],native_ids:{},receipts:[]};
 const tank=renderToStaticMarkup(React.createElement(RobotControl,{...base,robot:'tank'}));
 if(!tank.includes('Hold to move forward')||!tank.includes('disabled=""'))throw Error('Directions must be disabled before native control is enabled');
 const foreign=renderToStaticMarkup(React.createElement(RobotControl,{...base,session:{...session,robot_id:'tank',state:'recording',recording:{active:true}}}));
 if(!foreign.includes('Resume active session'))throw Error('Active recording must not be replaced');
 const {startControl}=await server.ssrLoadModule('/src/features/startControl.ts');
 const originalFetch=globalThis.fetch;const originalDocument=globalThis.document;
 globalThis.document={hidden:false,hasFocus:()=>true,querySelector:()=>null};
 for(const scenario of ['normal','stop-during-prepare','cancel-during-prepare']) {
  const calls=[];let prepared=false;let enabled=false;const cancel=new AbortController();
  globalThis.fetch=async(path,options={})=>{
   options.signal?.throwIfAborted();const body=options.body?JSON.parse(options.body):null;calls.push({path,body});
   let value={...session,state:prepared?'prepared':'selected',revision:prepared?1:0,permitted_actions:prepared?['enable_control']:['prepare_session'],readiness:{native_stop_generation:scenario==='stop-during-prepare'&&prepared?8:7}};
   if(body?.action==='prepare_session'){prepared=true;if(scenario==='cancel-during-prepare')cancel.abort();value={status:'accepted'};}
   if(body?.action==='enable_control'){enabled=scenario==='normal';value={status:enabled?'accepted':'rejected',message:'STOP generation changed'};}
   return new Response(JSON.stringify(value),{headers:{'Content-Type':'application/json'}});
  };
  let failed=false;try{await startControl('so101',null,{retain(){},phase(){},ready:()=> 'epoch-before-stop'},cancel.signal);}catch{failed=true;}
  if(scenario==='normal'&&(!enabled||failed))throw Error('One explicit Start must prepare and enable');
  if(scenario!=='normal'&&(!failed||enabled))throw Error('Cancellation or STOP must prevent control');
  const enable=calls.find(call=>call.body?.action==='enable_control');
  if(enable&&(enable.body.arguments.expected_native_generation!==7||enable.body.arguments.expected_input_epoch!=='epoch-before-stop'))throw Error('Captured STOP/focus identity must survive preparation');
 }
 globalThis.fetch=originalFetch;globalThis.document=originalDocument;
 console.log('Control rendering, explicit Start, STOP fencing and cancellation passed with fake transports.');
}finally{await server.close();}
