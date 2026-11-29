import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab');
 await page.locator('.sidebar').getByRole('button',{name:'Projects',exact:true}).click();
 await page.getByRole('button').filter({has:page.getByRole('heading',{name:'Smart Swarm',exact:true})}).click();
 await page.getByRole('button',{name:'Open task',exact:true}).first().click();
});

async function packets(request:APIRequestContext,recording:boolean) {
 const calls=await(await request.get('/fixture/calls')).json();
 return calls.filter((row:any)=>row.path==='/api/lab/manual/input'&&row.accepted===true&&row.fixture_recording===recording);
}

async function jogReplay(page:Page,request:APIRequestContext,recording=false) {
 for(const [index,joint] of [[0,'shoulder_pan'],[5,'gripper']] as const) {
  const before=(await packets(request,recording)).length;
  const button=page.locator('.joint-row').nth(index).getByRole('button').last();
  await expect(button).toBeEnabled();await button.hover();await page.mouse.down();
  try {await expect.poll(async()=>(await packets(request,recording)).slice(before).some((row:any)=>row.body.velocities[joint]===1)).toBe(true);}
  finally {await page.mouse.up();}
  await expect.poll(async()=>(await packets(request,recording)).slice(before).at(-1)?.body.velocities).toEqual({});
 }
}

async function qualifyReplay(page:Page,request:APIRequestContext,mode='manual') {
 await expect(page.getByLabel('SO101 input mode')).toBeVisible();
 await page.getByLabel('SO101 input mode').selectOption(mode);
 await page.getByRole('button',{name:'Capture current station views',exact:true}).click();
 await page.getByRole('button',{name:'Begin attended check',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Native control enabled',exact:true})).toBeVisible();
 if(mode==='manual')await jogReplay(page,request);
 await page.getByRole('button',{name:'STOP SO101',exact:true}).click();
 const label=mode==='leader'?'I observed framing, native leader tracking and the physical STOP procedure in this check.':
  'I observed framing, follower-only manual joint/gripper movement and the physical STOP procedure in this check.';
 await page.getByLabel(label).check();
 await page.getByRole('button',{name:'Confirm framing, tracking and STOP',exact:true}).click();
 await page.getByRole('button',{name:'Open next attempt',exact:true}).click();
 await expect(page.getByRole('heading',{level:1,name:'SO101 component placement 1 of 4',exact:true})).toBeVisible();
 await page.getByLabel('SO101 input mode').selectOption(mode);
 await expect(page.getByLabel('SO101 input mode')).toHaveValue(mode);
 await page.getByRole('button',{name:'Prepare attempt',exact:true}).click();
 await expect(page.getByLabel('SO101 input mode')).toHaveValue(mode);
 await expect(page.getByLabel('SO101 input mode')).toBeDisabled();
}

async function recordReplay(page:Page,request:APIRequestContext) {
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Native control enabled',exact:true})).toBeVisible();
 await jogReplay(page,request);
 await page.getByRole('button',{name:'Start recording',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish and save',exact:true})).toBeEnabled();
 const native=(await(await request.get('/api/lab/v1/overview')).json()).native.studio.data;
 expect(native.recording.active).toBe(true);expect(native.teleoperation.active).toBe(false);
 await jogReplay(page,request,true);
 await page.getByRole('button',{name:'Finish and save',exact:true}).click();
 await expect(page.getByText('Raw native recording saved. Scientific admission is checked separately.',{exact:true})).toBeVisible();
}

test('Smart Swarm actual facade replay completes pilot and preserves technical failure',async({page,request},info)=>{
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 await qualifyReplay(page,request);
 expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.path==='/api/record/start')).toHaveLength(0);
 await recordReplay(page,request);
 await page.getByLabel('Placement outcome',{exact:true}).selectOption('placement_failed');
 await page.getByLabel('Assistance at this event',{exact:true}).selectOption('attended_native_motion');
 await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();
 await page.getByRole('button',{name:'Validate saved attempt',exact:true}).click();
 await expect(page.getByText('Attempt retained for review',{exact:true})).toBeVisible();
 await expect(page.getByText(/Technical replay retained/).first()).toBeVisible();
 await page.screenshot({path:info.outputPath('smart-swarm-technical-pilot-retained.png'),fullPage:true});
 const before=await (await request.get('/fixture/swarm-state')).json();
 expect(before.physical).toBe(false);expect(before.progress.source_groups.scopes.component_pilot.saved_raw).toBe(1);
 expect(before.progress.admitted_story).toBe(0);
 await page.reload();
 await page.locator('.sidebar').getByRole('button',{name:'Projects',exact:true}).click();
 await page.getByRole('button').filter({has:page.getByRole('heading',{name:'Smart Swarm',exact:true})}).click();
 await page.getByRole('button',{name:'Resume session',exact:true}).click();
 await expect(page.getByText('Attempt retained for review',{exact:true})).toBeVisible();
 expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.path==='/api/record/start')).toHaveLength(1);
});

test('Smart Swarm interrupted replay allocates a new attempt without overwriting raw evidence',async({page,request})=>{
 await qualifyReplay(page,request);await recordReplay(page,request);
 await page.getByText('Other available project steps',{exact:true}).click();
 await page.getByLabel('Available project step').selectOption('close_incomplete');
 await page.getByLabel('Reason for incomplete attempt').fill('Technical replay interrupted before outcome observation');
 await page.getByRole('button',{name:'Retain interrupted attempt',exact:true}).click();
 const before=await (await request.get('/fixture/swarm-state')).json();
 await page.getByLabel('Available project step').selectOption('replace_attempt');
 await page.getByRole('button',{name:'Prepare replacement attempt',exact:true}).click();
 await page.getByRole('button',{name:'Open replacement attempt',exact:true}).click();
 await expect(page.getByRole('button',{name:'Prepare attempt',exact:true})).toBeVisible();
 const after=await (await request.get('/fixture/swarm-state')).json();
 expect(after.raw_hashes).toEqual(before.raw_hashes);
 expect(after.progress.source_groups.scopes.component_pilot.saved_raw).toBe(1);
 expect(after.replacements.attempts).toHaveLength(1);
 expect(after.replacements.attempts[0].split).toBe('development');
 expect(after.progress.source_groups.scopes.component_pilot.source_groups.outstanding_replacements).toBe(0);
});

for(const scenario of ['unknown','relocation']) {
 test(`Smart Swarm ${scenario} respects recorder authority without replaying Start`,async({page,request})=>{
  const data=await (await request.post(`/fixture/swarm-${scenario}`)).json();
  const snapshot=await (await request.post('/api/lab/v1/select',{data:{project_id:'smart-swarm',task_id:data.task_id}})).json();
  await page.evaluate(value=>{
   localStorage.setItem('homebrain-session',value.session_id);
   window.dispatchEvent(new CustomEvent('homebrain-selected-session',{detail:value}));
  },snapshot);
  if(scenario==='unknown') {
   await page.getByRole('button',{name:'Reconcile native state',exact:true}).click();
   await expect(page.getByLabel('Available project step')).toContainText('Prepare replacement attempt');
  } else {
   await expect(page.getByRole('button',{name:'Confirm observed event',exact:true})).toBeEnabled();
   await expect(page.getByRole('button',{name:'Start control',exact:true})).toHaveCount(0);
   await expect(page.getByLabel('Directly observed change')).toBeVisible();
  }
  expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.path==='/api/record/start')).toHaveLength(0);
 });
}

test('Smart Swarm leader alternative stays explicit and starts no recording during qualification',async({page,request})=>{
 await qualifyReplay(page,request,'leader');
 expect((await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.path==='/api/record/start')).toHaveLength(0);
 expect(await packets(request,false)).toHaveLength(0);
 expect((await(await request.get('/fixture/swarm-state')).json()).physical).toBe(false);
});


test('SO101 writer handover clears earlier held input and requires a fresh press',async({page,request})=>{
 await qualifyReplay(page,request);
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Native control enabled',exact:true})).toBeVisible();
 const beforeShortcut=(await packets(request,false)).length;
 await page.evaluate(()=>window.dispatchEvent(new KeyboardEvent('keydown',{code:'KeyR',ctrlKey:true,bubbles:true})));
 await page.waitForTimeout(120);expect((await packets(request,false)).length).toBe(beforeShortcut);
 await page.keyboard.down('KeyQ');
 await expect.poll(async()=>(await packets(request,false)).some((row:any)=>row.body.velocities.shoulder_pan===1)).toBe(true);
 await page.getByRole('button',{name:'Start recording',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish and save',exact:true})).toBeEnabled();
 await page.keyboard.down('KeyQ');await page.waitForTimeout(320);
 expect((await packets(request,true)).some((row:any)=>Object.values(row.body.velocities).some(value=>value!==0))).toBe(false);
 await page.keyboard.up('KeyQ');await page.keyboard.down('KeyQ');
 await expect.poll(async()=>(await packets(request,true)).some((row:any)=>row.body.velocities.shoulder_pan===1)).toBe(true);
 await page.keyboard.up('KeyQ');
 await expect.poll(async()=>(await packets(request,true)).at(-1)?.body.velocities).toEqual({});
 await page.getByRole('button',{name:'Finish and save',exact:true}).click();
 await expect(page.getByText('Raw native recording saved. Scientific admission is checked separately.',{exact:true})).toBeVisible();
});
