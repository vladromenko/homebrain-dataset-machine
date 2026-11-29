import {test,expect,type Page} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.addInitScript(()=>localStorage.setItem('homebrain-page','Projects'));
 await page.goto('/lab');
});

async function start(page:Page,robot:string) {
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
}

test('landing migrates old navigation and exposes all robot intents',async({page},info)=>{
 await expect(page.getByRole('button',{name:'Control',exact:true})).toHaveCount(3);
 for(const robot of ['SO101','ROSMASTER','TANK']) {
  const card=page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})});
  await expect(card.getByRole('button',{name:'Record',exact:true})).toBeInViewport();
  await expect(card.getByRole('button',{name:'Sensors',exact:true})).toBeVisible();
  await expect(card.getByRole('button',{name:'Simulation',exact:true})).toBeVisible();
 }
 await page.screenshot({path:info.outputPath('nonphysical-landing.png'),fullPage:true});
});

for(const robot of ['SO101','ROSMASTER','TANK']) {
 test(`${robot} control-only never creates a native dataset or collection`,async({page,request})=>{
  await start(page,robot);
  const calls=await (await request.get('/fixture/calls')).json();
  expect(calls.filter((call:any)=>call.body && (call.path==='/api/datasets'||call.path.includes('/collections/')))).toEqual([]);
  if(robot==='ROSMASTER')await expect(page.getByRole('button',{name:'Enable mirror',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Stop control',exact:true}).click();
 });
}

test('Record -> Finish -> retained review -> Next remains on the robot workspace',async({page,request},info)=>{
 await start(page,'SO101');
 await page.getByRole('region',{name:'SO101 physical control'}).getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish recording',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Finish recording',exact:true}).click();
 await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible({timeout:15000});
 await expect(page.getByRole('button',{name:'Full recording workspace',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();
 await expect(page.getByRole('button',{name:'Next task',exact:true})).toBeVisible();
 const calls=await (await request.get('/fixture/calls')).json();
 expect(calls.filter((call:any)=>call.path==='/api/datasets'&&call.body)).toHaveLength(1);
 await page.screenshot({path:info.outputPath('nonphysical-retained-review.png'),fullPage:true});
});

test('reconnect after accepted Finish recovers receipt without repeating Record',async({page,request})=>{
 await start(page,'SO101');
 await page.getByRole('region',{name:'SO101 physical control'}).getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish recording',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Finish recording',exact:true}).click();
 await expect.poll(async()=>JSON.stringify(await (await request.get('/fixture/calls')).json())).toContain('/api/lab/record/finish');
 await page.reload();
 await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible({timeout:15000});
 const calls=await (await request.get('/fixture/calls')).json();
 expect(calls.filter((call:any)=>call.path==='/api/record/start')).toHaveLength(1);
});

for(const state of ['incomplete','unknown','needs_review']) {
 test(`retained ${state} keeps review and recovery visible`,async({page,request})=>{
  const saved=await (await request.post(`/fixture/retained/${state}`)).json();
  await page.evaluate(id=>localStorage.setItem('homebrain-session',id),saved.session_id);
  await page.reload();
  await expect(page.getByRole('button',{name:'Full recording workspace',exact:true})).toBeVisible();
  if(state==='needs_review') await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible();
  else {
   await expect(page.getByRole('button',{name:'Reconcile native state',exact:true})).toBeVisible();
   await expect(page.getByRole('button',{name:'Start control',exact:true})).toBeDisabled();
  }
 });
}

test('manual fault recovery preserves the separately selected recording',async({page,request})=>{
 const selected=await (await request.post('/fixture/retained/needs_review')).json();
 const controller=await (await request.post('/fixture/retained/incomplete?manual=true')).json();
 await page.evaluate(({selected,controller})=>{
  localStorage.setItem('homebrain-session',selected);localStorage.setItem('homebrain-control-session',controller);
 },{selected:selected.session_id,controller:controller.session_id});
 await page.reload();
 await page.getByRole('button',{name:'Reconcile native state',exact:true}).click();
 await expect(page.getByRole('button',{name:'Close control session',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Close control session',exact:true}).click();
 await expect.poll(()=>page.evaluate(()=>localStorage.getItem('homebrain-control-session'))).toBeNull();
 expect(await page.evaluate(()=>localStorage.getItem('homebrain-session'))).toBe(selected.session_id);
});

for(const tab of ['Simulation','Sensors & models']) {
 test(`leaving physical Control for ${tab} releases its input owner`,async({page,request})=>{
  await start(page,'ROSMASTER');
  const before=(await (await request.get('/fixture/calls')).json()).length;
  await page.getByRole('tab',{name:tab,exact:true}).click();
  await expect.poll(async()=> (await (await request.get('/fixture/native-state')).json()).controlled).toBe(false);
  const calls=(await (await request.get('/fixture/calls')).json()).slice(before);
  expect(calls.filter((call:any)=>call.body && call.path.includes('/teleoperation/start'))).toEqual([]);
 });
}

test('ordinary leader recording reuses the selected native wrist dataset without creating one',async({page,request})=>{
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByLabel('SO101 input mode').selectOption('leader');
 await page.getByLabel('Recording dataset',{exact:true}).selectOption('ds_'+'b'.repeat(16));
 await expect(page.getByText(/FIXTURE ONLY retained task/)).toBeVisible();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 await page.getByRole('region',{name:'SO101 physical control'}).getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish recording',exact:true})).toBeVisible();
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.filter((row:any)=>row.path==='/api/datasets'&&row.body)).toHaveLength(0);
 const start=calls.find((row:any)=>row.path==='/api/record/start');
 expect(start.body.dataset_id).toBe('ds_'+'b'.repeat(16));
 expect(start.body.input_mode).toBe('leader');
 await expect(page.getByLabel('Recording dataset',{exact:true})).toBeDisabled();
 await expect(page.getByLabel('Recording dataset',{exact:true})).toHaveValue('ds_'+'b'.repeat(16));
 await expect(page.getByText(/FIXTURE ONLY retained task/)).toBeVisible();
});

test('SO101 card Record preserves chosen leader and existing dataset through Prepare',async({page,request})=>{
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Record',exact:true}).click();
 await page.getByLabel('Recording dataset',{exact:true}).selectOption('ds_'+'b'.repeat(16));
 await page.getByLabel('SO101 input mode').selectOption('leader');
 await page.getByRole('button',{name:'Prepare session',exact:true}).click();
 await expect(page.getByLabel('Recording dataset',{exact:true})).toHaveValue('ds_'+'b'.repeat(16));
 await expect(page.getByLabel('Recording dataset',{exact:true})).toBeDisabled();
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.filter((row:any)=>row.path==='/api/datasets'&&row.body)).toHaveLength(0);
 expect(calls.filter((row:any)=>row.path.startsWith('/api/teleoperation/start')||row.path==='/api/record/start')).toHaveLength(0);
 const id=await page.evaluate(()=>localStorage.getItem('homebrain-session'));
 const selected=await(await request.get('/api/lab/v1/sessions/'+id)).json();
 expect(selected.native_ids.dataset_id).toBe('ds_'+'b'.repeat(16));
 expect(selected.project_state.input_mode).toBe('leader');
});
