import {test,expect,type Page} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab');
 await page.locator('.sidebar').getByRole('button',{name:'Projects',exact:true}).click();
 await page.getByRole('button').filter({has:page.getByRole('heading',{name:'Smart Swarm',exact:true})}).click();
 await page.getByRole('button',{name:'Open task',exact:true}).first().click();
});

async function qualifyReplay(page:Page) {
 await page.getByRole('button',{name:'Capture current station views',exact:true}).click();
 await page.getByRole('button',{name:'Begin attended check',exact:true}).click();
 await page.getByRole('button',{name:'Enable native control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Native control enabled',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'STOP SO101',exact:true}).click();
 await page.getByLabel('I observed framing, native leader tracking and the physical STOP procedure in this check.').check();
 await page.getByRole('button',{name:'Confirm framing, tracking and STOP',exact:true}).click();
 await page.getByRole('button',{name:'Open next attempt',exact:true}).click();
 await page.getByRole('button',{name:'Prepare attempt',exact:true}).click();
}

async function recordReplay(page:Page) {
 await page.getByRole('button',{name:'Enable native control',exact:true}).click();
 await page.getByRole('button',{name:'Start recording',exact:true}).click();
 await page.getByRole('button',{name:'Finish and save',exact:true}).click();
 await expect(page.getByText('Raw native recording saved. Scientific admission is checked separately.',{exact:true})).toBeVisible();
}

test('Smart Swarm actual facade replay completes pilot and preserves technical failure',async({page,request},info)=>{
 await qualifyReplay(page);
 expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.path==='/api/record/start')).toHaveLength(0);
 await recordReplay(page);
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
 await qualifyReplay(page);await recordReplay(page);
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
   await expect(page.getByRole('button',{name:'Enable native control',exact:true})).toHaveCount(0);
   await expect(page.getByLabel('Directly observed change')).toBeVisible();
  }
  expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.path==='/api/record/start')).toHaveLength(0);
 });
}
