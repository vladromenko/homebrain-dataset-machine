import {test,expect} from '@playwright/test';

test('ordinary motor collection link prepares and reloads the same task without native Start',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab?project=demonstrations&task=so101-placement');
 await expect(page.getByRole('heading',{name:'Place a cube in the marked box',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Prepare session',exact:true}).click();
 await expect(page.getByRole('button',{name:'Enable control',exact:true})).toBeVisible();
 const session=await page.evaluate(()=>localStorage.getItem('homebrain-session'));
 await page.reload();await expect(page.getByRole('button',{name:'Enable control',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>localStorage.getItem('homebrain-session'))).toBe(session);
 await expect(page).toHaveURL(/project=demonstrations&task=so101-placement/);
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.some((row:any)=>row.path==='/api/record/start'||row.path.includes('/api/teleoperation/start'))).toBe(false);
});

test('direct station link opens the selected task with visible mode and no motion',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const session={contract_version:'homebrain.lab.v1',session_id:'station-setup',project_id:'smart-swarm',task_id:'station-setup',
  robot_id:'so101',domain:'physical',revision:1,state:'attended_setup',instruction:'Capture views and begin a new check.',
  permitted_actions:['capture_station','begin_attended_check'],native_ids:{},readiness:{native_control_active:false},
  recording:{active:false,state:'idle'},receipts:[],pending_work:[],blockers:[],project_state:{operator:{
   task_kind:'station',ordered_phases:['setup'],current_phase:'setup',participants:[],observation_fields:[],
   phase_authority:{recorder:'studio',control_target:null,subject_robot:'so101'},
   recommended_action:{action:'capture_station',prerequisites:[]}}}};
 let selections=0;const actions:string[]=[];
 await page.route('**/api/lab/v1/select',route=>{
  expect(route.request().postDataJSON()).toEqual({project_id:'smart-swarm',task_id:'station-setup'});
  selections++;return route.fulfill({json:session});
 });
 await page.route('**/api/lab/v1/sessions/station-setup',route=>route.fulfill({json:session}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:{project_id:'smart-swarm',task_id:'station-setup',title:'Verify the SO101 station',setup:[],camera_roles:['top']}}));
 page.on('request',request=>{if(request.method()==='POST'&&request.url().includes('/api/'))actions.push(new URL(request.url()).pathname);});
 await page.goto('/lab?project=smart-swarm&task=station-setup');
 await expect(page.getByRole('heading',{name:'Verify the SO101 station',exact:true})).toBeVisible();
 await expect(page.getByLabel('SO101 input mode',{exact:true})).toHaveValue('leader');
 await expect(page.getByRole('button',{name:'Capture current station views',exact:true})).toBeEnabled();
 await expect(page.getByRole('button',{name:'Start control',exact:true})).toHaveCount(0);
 expect(selections).toBe(1);expect(actions.filter(path=>path!=='/api/lab/v1/view-context')).toEqual(['/api/lab/v1/select']);
});


test('explicit replacement selection updates the link and survives reload without starting hardware',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const parent='so101-technical-hardware-check',child=parent+'-attempt-2';const selections:string[]=[];
 function snapshot(id:string){return {contract_version:'homebrain.lab.v1',session_id:id,project_id:'smart-swarm',task_id:id,robot_id:'so101',domain:'physical',revision:1,
  state:id===parent?'incomplete':'prepare',instruction:'Read-only replacement fixture.',permitted_actions:[],native_ids:{},readiness:{native_control_active:false},recording:{active:false,state:'idle'},receipts:[],pending_work:[],blockers:[],
  project_state:{operator:{task_kind:'technical_hardware_check',ordered_phases:['prepare','retained'],current_phase:id===parent?'retained':'prepare',participants:[],observation_fields:[],
   phase_authority:{recorder:'studio',control_target:null,subject_robot:'so101'},recommended_action:{action:null},
   next_eligible_task:id===parent?{task_id:child,parent_attempt_id:parent}:null}}};}
 await page.route('**/api/lab/v1/select',route=>{const id=route.request().postDataJSON().task_id;selections.push(id);return route.fulfill({json:snapshot(id)});});
 await page.route('**/api/lab/v1/sessions/*',route=>route.fulfill({json:snapshot(route.request().url().split('/').at(-1)!)}));
 await page.route('**/api/lab/v1/task-card?*',route=>{const id=new URL(route.request().url()).searchParams.get('task_id')!;return route.fulfill({json:{project_id:'smart-swarm',task_id:id,title:id===parent?'Retained task':'Replacement task',setup:[],camera_roles:['top']}});});
 await page.goto('/lab?project=smart-swarm&task='+parent);
 await page.getByRole('button',{name:'Open replacement attempt',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Replacement task',exact:true})).toBeVisible();
 await expect(page).toHaveURL(new RegExp('task='+child+'$'));
 await page.reload();await expect(page.getByRole('heading',{name:'Replacement task',exact:true})).toBeVisible();
 expect(selections.at(-1)).toBe(child);
 const calls=await(await request.get('/fixture/calls')).json();expect(calls.some((call:any)=>call.path==='/api/record/start'||call.path.includes('/api/teleoperation/start'))).toBe(false);
});

test('completed ordinary full task offers an explicit next attempt without starting hardware',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const prior=await(await request.post('/fixture/retained/needs_review')).json();
 await page.goto('/lab?project=demonstrations&task=so101-placement');
 await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();
 await page.getByRole('button',{name:'Next task',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Recording tasks',exact:true})).toBeVisible();
 await page.locator('.task-row').filter({has:page.getByRole('heading',{name:'Place a cube in the marked box',exact:true})}).getByRole('button',{name:'Open task',exact:true}).click();
 await expect(page.getByRole('button',{name:'Prepare session',exact:true})).toBeVisible();
 const next=await page.evaluate(()=>localStorage.getItem('homebrain-session'));expect(next).not.toBe(prior.session_id);
 await page.reload();await expect(page.getByRole('button',{name:'Prepare session',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>localStorage.getItem('homebrain-session'))).toBe(next);
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.some((row:any)=>row.path==='/api/record/start'||row.path.includes('/api/teleoperation/start'))).toBe(false);
});
