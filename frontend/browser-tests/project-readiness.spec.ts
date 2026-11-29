import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

const capabilities={input_modes:['manual','leader'],joints:['shoulder_pan','shoulder_lift','elbow_flex','wrist_flex','wrist_roll','gripper'].map(name=>
 ({name,label:name.replaceAll('_',' '),min:0,max:100,unit:name==='gripper'?'percent_calibrated_range':'degrees'}))};

async function devIndex(page:Page,request:APIRequestContext) {
 const origin=process.env.HOMEBRAIN_SETUP_DEV_ORIGIN;if(!origin)return;
 const html=await(await request.get(`${origin}/lab-assets/`)).text();
 await page.route('**/lab-assets/**',async route=>{const url=new URL(route.request().url());
  const response=await request.get(origin+url.pathname+url.search);await route.fulfill({response});});
 await page.route('**/lab',route=>route.fulfill({contentType:'text/html',body:html}));
}

async function station(page:Page,request:APIRequestContext,active:boolean,confirm=false) {
 const session:any={contract_version:'homebrain.lab.v1',session_id:'project-readiness-fixture',project_id:'smart-swarm',task_id:'station-setup',
  robot_id:'so101',domain:'physical',revision:1,state:'attended_setup',instruction:'Nonphysical readiness fixture.',
  permitted_actions:confirm?['confirm_attended_check']:[],native_ids:{},readiness:{native_control_active:active,native_control_owned:active,native_stop_generation:7},
  recording:{active:false,state:'idle'},receipts:[],pending_work:[],blockers:[],project_state:{input_mode:'manual',operator:{task_kind:'station',
   ordered_phases:['setup','review'],current_phase:'setup',participants:[],instructions:{},phase_authority:{recorder:'studio',control_target:'so101',subject_robot:'so101'},
   recommended_action:{action:confirm?'confirm_attended_check':null,label:'Fixture readback'}}}};
 const link:any={focused:true,caps:capabilities,active,writer:false,measured:[1.25,2.5,3.75,4,5,6]};
 await page.route('**/api/lab/v1/sessions/project-readiness-fixture',route=>route.fulfill({json:session}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:{project_id:'smart-swarm',task_id:'station-setup',title:'Readiness fixture',camera_roles:['top'],setup:[],setup_media:[]}}));
 await page.routeWebSocket('**/api/lab/v1/control/**',socket=>socket.onMessage(raw=>{
  const packet=JSON.parse(String(raw));if(packet.kind!=='heartbeat')return;
  socket.send(JSON.stringify({kind:'browser_lease',focused:link.focused,input_epoch:'fixture-epoch',input_window:'fixture-window'}));
  socket.send(JSON.stringify({kind:'native_status',data:{manual:link.caps,teleoperation:{active:link.active,measured_joints:link.measured},recording:{active:link.writer}}}));
 }));
 await devIndex(page,request);await page.addInitScript(()=>localStorage.setItem('homebrain-session','project-readiness-fixture'));
 return {session,link,open:async()=>{await page.goto('/lab');await page.getByRole('button',{name:'Resume current attempt',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Readiness fixture',exact:true})).toBeVisible();}};
}

test.beforeEach(async({context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
});

test('attended confirmation waits for STOP and closed native control',async({page,request})=>{
 const state=await station(page,request,true,true);await state.open();
 await page.getByLabel('I observed framing, follower-only manual joint/gripper movement and the physical STOP procedure in this check.').check();
 const confirm=page.getByRole('button',{name:'Confirm framing, tracking and STOP',exact:true});
 await expect(confirm).toBeDisabled();await expect(page.getByText('Use STOP SO101 and wait for native closure before confirming this check.',{exact:true})).toBeVisible();
 state.session.readiness.native_control_active=false;state.session.readiness.native_control_owned=false;state.session.revision++;
 await expect(confirm).toBeEnabled();
});

test('project Start waits for integer generation focused proof and native capabilities',async({page,request})=>{
 const state=await station(page,request,false);delete state.session.readiness.native_stop_generation;state.link.focused=false;state.link.caps=null;await state.open();
 const start=page.getByRole('button',{name:'Start control',exact:true});await expect(start).toBeDisabled();
 await expect(page.getByText('Waiting for the native STOP generation before Start control.',{exact:true})).toBeVisible();
 state.session.readiness.native_stop_generation=7;state.session.revision++;
 await expect(page.getByText('Keep this workspace focused and wait for its control lease before Start control.',{exact:true})).toBeVisible();
 state.link.focused=true;
 await expect(page.getByText('Waiting for native SO101 joint capabilities before Start control.',{exact:true})).toBeVisible();
 state.link.caps=capabilities;await expect(start).toBeEnabled();
 const calls=await(await request.get('/fixture/calls')).json();expect(calls.some((row:any)=>row.path.startsWith('/api/teleoperation/start'))).toBe(false);
});

test('joint measured feedback disappears when stopped or the native writer owns recording',async({page,request})=>{
 const state=await station(page,request,true);await state.open();const joint=page.locator('.joint-row').first();
 await expect(joint.getByText('Measured: 1.25 degrees',{exact:true})).toBeVisible();
 state.link.active=false;state.link.writer=true;
 await expect(joint.getByText('Measured feedback unavailable',{exact:true})).toBeVisible();await expect(joint).not.toContainText('Measured: 1.25');
});
