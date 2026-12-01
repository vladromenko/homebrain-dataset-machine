import {test,expect} from '@playwright/test';

for(const state of ['observe','retained'])test(`Smart ${state} exposes its exact saved frames before outcome confirmation`,async({page,request,context,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const session=await(await request.post('/fixture/retained/'+state)).json();
 session.project_id='smart-swarm';session.native_ids.native_episode_id='episode-status-fixture';
 session.native_ids.studio_dataset_id=session.native_ids.dataset_id;session.recording={state:'stopped',active:false};
 session.permitted_actions=['close_incomplete'];
 await page.route('**/api/lab/v1/sessions/'+session.session_id,route=>route.fulfill({json:session}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:{project_id:'smart-swarm',task_id:session.task_id,
  title:'Saved component fixture',setup:[],camera_roles:['top','wrist']}}));
 await page.addInitScript(id=>{localStorage.setItem('homebrain-session',id);localStorage.setItem('homebrain-page','Projects');},session.session_id);
 await page.goto('/lab');
 await page.getByRole('button',{name:'Resume current attempt',exact:true}).click();
 await expect(page.getByRole('button',{name:'Review saved frames',exact:true})).toBeVisible();
 await expect(page.locator('.recording-status')).toContainText('episode-status-fixture');
 await page.reload();await page.getByRole('button',{name:'Resume current attempt',exact:true}).click();
 await expect(page.getByRole('button',{name:'Review saved frames',exact:true})).toBeVisible();
});

test('native recording status waits for increasing samples and shows its actual duration',async({page,request,context,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const session=await(await request.post('/fixture/retained/recording')).json();
 session.recording={state:'recording',active:true,session_id:'native-status-fixture',episode_id:'episode-status-fixture',
  frames_written:0,episode_elapsed_s:2,settings:{episode_seconds:17}};
 session.permitted_actions=['finish_recording'];
 await page.route('**/api/lab/v1/sessions/'+session.session_id,route=>route.fulfill({json:session}));
 await page.addInitScript(id=>localStorage.setItem('homebrain-session',id),session.session_id);
 await page.goto('/lab');
 const status=page.locator('.recording-status');
 await expect(status).toContainText('Waiting for native samples');
 await expect(status).toContainText('Automatic finish: 17 s');
 session.recording.frames_written=4;
 await expect(status).toContainText('4 native frames');
 await expect(status.getByText('recording',{exact:true})).toBeVisible();
 await page.reload();
 await expect(status).toContainText('Waiting for native samples');
 session.recording.frames_written=8;
 await expect(status.getByText('recording',{exact:true})).toBeVisible();
 session.recording={...session.recording,state:'saving',active:false};
 await expect(status.getByText('saving',{exact:true})).toBeVisible();
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.filter((row:any)=>row.path==='/api/record/start')).toEqual([]);
});
