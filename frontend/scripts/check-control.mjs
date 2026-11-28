import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
const server=await createServer({root,server:{middlewareMode:true}});
try {
 const {RobotControl}=await server.ssrLoadModule('/src/features/RobotControl.tsx');
 const base={robot:'so101',session:null,retain(){},actions:{busy:false,act(){}},openTask(){},control:{connected:false,send(){},clear(){}},onControlView(){}};
 const empty=renderToStaticMarkup(React.createElement(RobotControl,base));
 if(!empty.includes('Prepare SO101 control'))throw Error('No visible direct preparation button');
 const session={session_id:'fixture',project_id:'demonstrations',robot_id:'so101',state:'prepared',project_state:{},permitted_actions:['enable_control'],recording:{},pending_work:[],blockers:[],native_ids:{},receipts:[]};
 const ready=renderToStaticMarkup(React.createElement(RobotControl,{...base,session}));
 if(!ready.includes('Enable control')||!ready.includes('disabled=""'))throw Error('Explicit Enable must be visible and blocked before input connection');
 const archive=renderToStaticMarkup(React.createElement(RobotControl,{...base,session:{...session,project_state:{archive_inspection:true}}}));
 if(!archive.includes('Prepare SO101 control'))throw Error('Archive selection hides manual preparation');
 const foreign=renderToStaticMarkup(React.createElement(RobotControl,{...base,session:{...session,robot_id:'tank',state:'recording',recording:{active:true}}}));
 if(!foreign.includes('Resume active session')||foreign.includes('>Prepare SO101 control<'))throw Error('Active recording must not be replaced');
 const {prepareControl}=await server.ssrLoadModule('/src/features/controlSession.ts');
 const calls=[];const originalFetch=globalThis.fetch;
 globalThis.fetch=async(path,options)=>{calls.push({path,body:options.body?JSON.parse(options.body):null});return new Response(JSON.stringify(path.endsWith('/actions')?{status:'pending'}:session),{headers:{'Content-Type':'application/json'}});};
 try{await prepareControl('so101',()=>{});}finally{globalThis.fetch=originalFetch;}
 if(calls.length!==3||calls[1].body.action!=='prepare_session'||calls.some(call=>call.body?.action==='enable_control'))throw Error('Preparation must not enable hardware');
 console.log('Direct control rendering and non-actuating preparation checks passed; physical interaction remains separate.');
}finally{await server.close();}
