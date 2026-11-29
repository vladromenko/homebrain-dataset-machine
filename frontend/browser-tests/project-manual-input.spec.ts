import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

test.beforeEach(async({context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
});

async function projectControl(page:Page,request:APIRequestContext,phase:string,target:string|null='so101') {
 await page.goto('/lab');
 await page.locator('.robot-entry').first().getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 const id=await page.evaluate(()=>localStorage.getItem('homebrain-control-session'));
 const session=await(await request.get(`/api/lab/v1/sessions/${id}`)).json();
 session.project_id='smart-swarm';session.task_id=phase==='attended_setup'?'station-setup':'component-pilot-1';session.state=phase;
 session.permitted_actions=[];session.readiness.native_control_active=true;session.readiness.native_control_owned=true;
 session.project_state={...session.project_state,control_only:false,operator:{task_kind:phase==='attended_setup'?'station':'component_pilot',
  ordered_phases:['setup','prepared','review'],current_phase:phase==='attended_setup'?'setup':phase,
  participants:[],instructions:{placement:'Nonphysical manual input regression'},
  phase_authority:{recorder:'studio',control_target:target,subject_robot:'so101'},recommended_action:{action:null,label:'Fixture readback'}}};
 const task={project_id:'smart-swarm',task_id:session.task_id,title:'Project manual input fixture',camera_roles:['top'],setup:[],setup_media:[]};
 await page.route(`**/api/lab/v1/sessions/${id}`,route=>route.fulfill({json:session}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:task}));
 await page.evaluate(value=>{window.dispatchEvent(new CustomEvent('homebrain-selected-session',{detail:value}));
  window.dispatchEvent(new CustomEvent('homebrain-control-session',{detail:value}));},session);
 await page.getByRole('button',{name:'Resume current attempt',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Project manual input fixture',exact:true})).toBeVisible();
}

async function manualPackets(request:APIRequestContext) {
 const calls=await(await request.get('/fixture/calls')).json();return calls.filter((row:any)=>row.path==='/api/lab/manual/input');
}

for(const phase of ['attended_setup','prepared']) {
 test(`project ${phase} sends held manual packets only after actual native enable and releases neutral`,async({page,request})=>{
  await projectControl(page,request,phase);
  const button=page.locator('.joint-row').first().getByRole('button').last();await expect(button).toBeEnabled();
  await button.hover();await page.mouse.down();
  await expect.poll(async()=>(await manualPackets(request)).at(-1)?.body.velocities.shoulder_pan).toBe(1);
  const sent=(await manualPackets(request)).at(-1).body;
  expect(sent.operation_id).toBeTruthy();expect(sent.expected_generation).toBe(7);expect(sent.issued_monotonic).toBeGreaterThan(0);
  await page.mouse.up();await expect.poll(async()=>(await manualPackets(request)).at(-1)?.body.velocities).toEqual({});
  expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(true);
 });
}

test('fixed observer phase denies manual keyboard input and releases the native controller',async({page,request})=>{
 await projectControl(page,request,'enabled',null);
 await expect(page.getByText(/No new motion in this phase/).first()).toBeVisible();
 const before=(await manualPackets(request)).length;
 await page.keyboard.down('KeyQ');await page.waitForTimeout(240);await page.keyboard.up('KeyQ');
 const extra=(await manualPackets(request)).slice(before);expect(extra.some((row:any)=>Object.values(row.body.velocities).some(value=>value!==0))).toBe(false);
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});


test('control retains operation identity through compact pending readbacks',async({page})=>{
 let polls=0;let operationId='';
 await page.route('**/api/lab/v1/actions',async route=>{
  const response=await route.fetch();const result=await response.json();
  if(route.request().postDataJSON().action!=='enable_control')return route.fulfill({response});
  operationId=result.operation_id;
  await route.fulfill({json:{status:'pending',operation_id:operationId}});
 });
 await page.route('**/api/lab/v1/operations/*',async route=>{
  expect(route.request().url().split('/').at(-1)).toBe(operationId);polls+=1;
  if(polls<=2)return route.fulfill({json:{status:'pending'}});
  await route.continue();
 });
 await page.goto('/lab');
 await page.locator('.robot-entry').first().getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 expect(polls).toBeGreaterThanOrEqual(3);
 await page.getByRole('button',{name:'STOP SO101',exact:true}).click();
});
