import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

test.beforeEach(async({context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
});

async function control(page:Page,robot:string) {
 await page.goto('/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();await expect(page.getByText('Control running',{exact:true})).toBeVisible();
}

async function record(page:Page,robot:string) {
 await control(page,robot);await page.getByRole('region',{name:`${robot} physical control`}).getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish recording',exact:true})).toBeVisible({timeout:12000});
}

async function starts(request:APIRequestContext,robot:string) {
 const calls=await(await request.get('/fixture/calls')).json();
 return calls.filter((row:any)=>robot==='TANK'?row.path==='/api/lab/record/start'&&row.body?.record===true:
  row.path==='fixture-ws/rosmaster'&&row.body?.action==='record_start');
}

async function selected(page:Page,request:APIRequestContext) {
 const id=await page.evaluate(()=>localStorage.getItem('homebrain-session'));
 return (await request.get(`/api/lab/v1/sessions/${id}`)).json();
}

for(const robot of ['ROSMASTER','TANK']) {
 for(const viewport of [{width:1440,height:900},{width:390,height:844}]) {
  test(`${robot} native save quality and observed failure remain reviewable at ${viewport.width}x${viewport.height}`,async({page,request})=>{
   await page.setViewportSize(viewport);await record(page,robot);await page.getByRole('button',{name:'Finish recording',exact:true}).click();
   await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible({timeout:15000});
   const saved=await selected(page,request);expect(saved.project_state.technical_validation.quality.status).toBe('pass');
   const receipt=saved.receipts.find((row:any)=>row.source==='Explorer').native_episode;
   expect(receipt.session).toBe(saved.native_ids.collection_id);expect(receipt.native_owner).toBe(saved.native_ids.recording_owner);
   expect(receipt.source).toBe('synthetic_test');expect(receipt.test_only).toBe(true);
   await page.getByLabel('Observed outcome').selectOption('failure');await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();
   await expect(page.getByRole('button',{name:'Next task',exact:true})).toBeVisible();
   expect((await selected(page,request)).project_state.outcome.label).toBe('failure');expect(await starts(request,robot)).toHaveLength(1);
   const catalog=await(await request.get('/api/lab/v1/catalog')).json();expect(catalog.explorer.episodes).toHaveLength(1);
  });
 }

 test(`${robot} reconnect after accepted Finish keeps the saved receipt without another Start`,async({page,request})=>{
  await page.setViewportSize({width:390,height:844});await record(page,robot);await page.getByRole('button',{name:'Finish recording',exact:true}).click();
  await expect.poll(async()=>{const calls=await(await request.get('/fixture/calls')).json();return calls.some((row:any)=>row.path==='/api/lab/record/finish'||row.body?.action==='record_finish');}).toBe(true);
  await page.reload();await expect(page.getByRole('region',{name:`${robot} physical control`})).toBeVisible();
  await expect(page.getByRole('img',{name:`${robot.toLowerCase()} front`,exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible({timeout:15000});
  const saved=await selected(page,request);expect(saved.native_ids.episode_id).toBeTruthy();expect(await starts(request,robot)).toHaveLength(1);
  await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();await expect(page.getByRole('button',{name:'Next task',exact:true})).toBeVisible();
  const reviewed=await selected(page,request);expect(reviewed.receipts.some((row:any)=>row.excluded&&row.training_eligible===false)).toBe(true);
 });

 test(`${robot} lost Start acknowledgement reconciles interrupted raw evidence without duplicate Start`,async({page,request})=>{
  await control(page,robot);let lost=false;
  await page.route('**/api/lab/v1/actions',async route=>{
   const body=route.request().postDataJSON();
   if(body.action==='start_recording'&&!lost){lost=true;await route.fetch();await route.abort('connectionclosed');}else await route.continue();
  });
  await page.getByRole('region',{name:`${robot} physical control`}).getByRole('button',{name:'Record',exact:true}).click();
  await expect.poll(async()=>(await starts(request,robot)).length).toBe(1);await expect.poll(()=>lost).toBe(true);
  await page.reload();await expect(page.getByRole('region',{name:`${robot} physical control`})).toBeVisible();
  await expect(page.getByRole('img',{name:`${robot.toLowerCase()} front`,exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:'Reconcile native state',exact:true})).toBeVisible({timeout:15000});
  await page.getByRole('button',{name:'Reconcile native state',exact:true}).click();await expect(page.getByRole('button',{name:'Next task',exact:true})).toBeVisible();
  expect(await starts(request,robot)).toHaveLength(1);
  const catalog=await(await request.get('/api/lab/v1/catalog')).json();expect(catalog.explorer.episodes).toHaveLength(1);
  expect(catalog.explorer.episodes[0].status).toBe('interrupted');expect(catalog.explorer.episodes[0].source).toBe('synthetic_test');
 });
}
