import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
const server=await createServer({root,server:{middlewareMode:true}});
try {
 const {ProjectAction}=await server.ssrLoadModule('/src/features/ProjectAction.tsx');
 const recovery={session_id:'technical-fixture',state:'record',revision:1,pending_work:[],readiness:{},
  native_ids:{studio_dataset_id:'technical-dataset'},recording:{active:false,dataset_id:'technical-dataset',session_id:'retained-native'},
  permitted_actions:['finish_recording','stop_recording'],project_state:{operator:{task_kind:'technical_hardware_check'}}};
 const render=session=>renderToStaticMarkup(React.createElement(ProjectAction,{session,busy:false,onAction(){throw Error('SSR must never perform actions');}}));
 const retained=render(recovery);
 if(!retained.includes('Retain interrupted attempt')||retained.includes('Stop native recording'))throw Error('Interrupted exact technical attempt must offer retention without restarting stopped controls');
 const foreign=render({...recovery,recording:{...recovery.recording,dataset_id:'foreign'}});
 if(foreign.includes('Retain interrupted attempt'))throw Error('Foreign dataset cannot offer technical retention');
 const active=render({...recovery,recording:{...recovery.recording,active:true}});
 if(!active.includes('Finish and save')||active.includes('Retain interrupted attempt'))throw Error('Active writer must retain normal Finish');
 const placement=render({...recovery,project_state:{operator:{task_kind:'component_pilot'}}});
 if(placement.includes('Retain interrupted attempt')||placement.includes('Finish and save'))throw Error('This technical recovery must not broaden scientific controls');
 console.log('SO101 technical retention rendering passed; inert SSR, no native calls.');
}finally{await server.close();}
