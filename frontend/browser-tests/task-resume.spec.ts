import {test,expect,type Page,type APIRequestContext,type BrowserContext} from '@playwright/test';

function pilot(mode='manual') {
 return {contract_version:'homebrain.lab.v1',session_id:'retained-pilot',project_id:'smart-swarm',task_id:'component-pilot-1',
  robot_id:'so101',domain:'physical',revision:4,state:'prepared',instruction:'Prepared nonphysical navigation fixture.',
  permitted_actions:['start_recording'],native_ids:{studio_dataset_id:'ds_retained_fixture'},
  readiness:{native_control_active:false,native_stop_generation:7},recording:{active:false,state:'idle'},receipts:[],pending_work:[],blockers:[],
  project_state:{input_mode:mode,input_mode_bound:true,operator:{task_kind:'component_pilot',ordered_phases:['prepared'],
   current_phase:'prepared',participants:[],observation_fields:[],input_mode:{selected:mode,source:'prepared_attempt'},
   phase_authority:{recorder:'studio',control_target:'so101',subject_robot:'so101'},recommended_action:{action:'start_recording',prerequisites:[]}}}};
}

async function retained(page:Page,request:APIRequestContext,context:BrowserContext,baseURL:string) {
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL}]);
 const manual=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'so101'}})).json();
 await context.addInitScript(id=>{localStorage.setItem('homebrain-session',id);localStorage.setItem('homebrain-control-session',id);},manual.session_id);
 const overview=await(await request.get('/api/lab/v1/overview')).json();overview.sessions=[pilot(),manual];
 await page.route('**/api/lab/v1/sessions/retained-pilot',route=>route.fulfill({json:pilot()}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:{project_id:'smart-swarm',task_id:'component-pilot-1',title:'Retained pilot fixture',setup:[],camera_roles:['top']}}));
 const sockets:string[]=[];await page.routeWebSocket('**/api/lab/v1/control/**',socket=>{sockets.push(socket.url());});
 return {overview,manual,sockets};
}

async function noNativeStart(request:APIRequestContext) {
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.filter((call:any)=>call.path==='/api/record/start'||call.path.includes('/api/teleoperation/start'))).toEqual([]);
}

test('explicit retained pilot resume releases an obsolete prepared manual target and preserves its mode',async({page,request,context,baseURL})=>{
 const fixture=await retained(page,request,context,baseURL!);
 await page.route('**/api/lab/v1/overview',route=>route.fulfill({json:fixture.overview}));
 await page.goto('/lab');
 await page.locator('.sidebar').getByRole('button',{name:'Projects',exact:true}).click();
 await page.getByRole('button').filter({has:page.getByRole('heading',{name:'Smart Swarm',exact:true})}).click();
 expect(await page.evaluate(()=>localStorage.getItem('homebrain-control-session'))).toBe(fixture.manual.session_id);
 await page.getByRole('button',{name:'Resume session',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Retained pilot fixture',exact:true})).toBeVisible();
 await expect.poll(()=>page.evaluate(()=>localStorage.getItem('homebrain-control-session'))).toBeNull();
 await expect.poll(()=>fixture.sockets.some(url=>url.endsWith('/control/retained-pilot'))).toBe(true);
 await expect(page.getByLabel('SO101 input mode',{exact:true})).toHaveValue('manual');
 await noNativeStart(request);
});

test('linked retained task waits for native idle then opens without selecting or starting a new attempt',async({page,request,context,baseURL})=>{
 const fixture=await retained(page,request,context,baseURL!);let active=true,selections=0;
 await page.route('**/api/lab/v1/overview',route=>route.fulfill({json:{...fixture.overview,native:{...fixture.overview.native,
  studio:{...fixture.overview.native.studio,data:{...fixture.overview.native.studio.data,teleoperation:{active}}}}}}));
 await page.route('**/api/lab/v1/select',route=>{selections++;return route.fulfill({json:pilot()});});
 await page.goto('/lab?project=smart-swarm&task=component-pilot-1');
 await expect(page.getByRole('alert').filter({hasText:'A native operation is active. Finish or stop it before opening the linked task.'})).toBeVisible();
 expect(fixture.sockets.some(url=>url.endsWith('/control/retained-pilot'))).toBe(false);expect(selections).toBe(0);
 active=false;
 await expect(page.getByRole('heading',{name:'Retained pilot fixture',exact:true})).toBeVisible({timeout:10000});
 await expect.poll(()=>page.evaluate(()=>localStorage.getItem('homebrain-control-session'))).toBeNull();
 expect(selections).toBe(0);await noNativeStart(request);
});

for(const blocked of ['changed-task','unresolved-owner']) {
 test(`resume preserves the earlier target when ${blocked} fails validation`,async({page,request,context,baseURL})=>{
  const fixture=await retained(page,request,context,baseURL!);
  if(blocked==='changed-task')await page.route('**/api/lab/v1/sessions/retained-pilot',route=>route.fulfill({json:{...pilot(),task_id:'another-task'}}));
  else await page.route(`**/api/lab/v1/sessions/${fixture.manual.session_id}`,route=>route.fulfill({json:{...fixture.manual,state:'unknown'}}));
  await page.route('**/api/lab/v1/overview',route=>route.fulfill({json:fixture.overview}));
  await page.goto('/lab');
  await page.locator('.sidebar').getByRole('button',{name:'Projects',exact:true}).click();
  await page.getByRole('button').filter({has:page.getByRole('heading',{name:'Smart Swarm',exact:true})}).click();
  await page.getByRole('button',{name:'Resume session',exact:true}).click();
  const reason=blocked==='changed-task'?'The retained session changed.':'A different native control session is active or unresolved.';
  await expect(page.getByRole('alert').filter({hasText:reason})).toBeVisible();
  expect(await page.evaluate(()=>localStorage.getItem('homebrain-control-session'))).toBe(fixture.manual.session_id);
  expect(fixture.sockets.some(url=>url.endsWith('/control/retained-pilot'))).toBe(false);await noNativeStart(request);
 });
}
