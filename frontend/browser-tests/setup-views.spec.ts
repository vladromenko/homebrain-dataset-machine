import {test,expect} from '@playwright/test';

const operator={task_kind:'component_pilot',ordered_phases:['setup','review','reset'],current_phase:'review',
 phase_authority:{recorder:'studio',control_target:null,subject_robot:'so101'},instructions:{placement:'Arrange the technical fixture on its saved station marks.'},
 participants:[],recommended_action:{action:'review',label:'Review saved evidence',prerequisites:[]},observation_fields:[]};

async function devIndex(page:any,request:any) {
 const origin=process.env.HOMEBRAIN_SETUP_DEV_ORIGIN;if(!origin)return;
 const html=await(await request.get(`${origin}/lab-assets/`)).text();
 await page.route('**/lab-assets/**',async route=>{const url=new URL(route.request().url());
  const response=await request.get(origin+url.pathname+url.search);await route.fulfill({response});});
 await page.route('**/lab',route=>route.fulfill({contentType:'text/html',body:html}));
}

test('captured setup references stay historical and outside live assistant frame context',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const session={contract_version:'homebrain.lab.v1',session_id:'captured-view-fixture',project_id:'smart-swarm',task_id:'component-pilot-1',
  robot_id:'so101',domain:'physical',revision:1,state:'needs_review',instruction:'Review the technical setup references.',permitted_actions:['review'],
  native_ids:{},readiness:{},recording:{active:false,state:'idle'},receipts:[],pending_work:[],blockers:[],project_state:{operator}};
 const task={project_id:'smart-swarm',task_id:session.task_id,title:'Technical setup view fixture',camera_roles:['top'],setup:[],setup_media:[]};
 const views={views:[{robot_id:'so101',role:'top',url:'/captured-setup-test.png',captured_at:'2026-11-28T12:00:00Z',
  source_age_ms:37,source:'Native Studio top setup capture',policy_input:false}],receipt_sha256:'a'.repeat(64),current_boot:false,geometry_requires_recheck:true,missing_views:{'tank/front':'No approved Tank setup image'}};
 let reads=0,intent:any=null;
 await page.route('**/api/lab/v1/sessions/captured-view-fixture',route=>route.fulfill({json:session}));
 await page.route('**/api/lab/v1/task-card?*',route=>route.fulfill({json:task}));
 await page.route('**/api/lab/v1/setup-views?*',route=>{reads++;return route.fulfill({json:views});});
 await page.route('**/captured-setup-test.png',route=>route.fulfill({contentType:'image/png',headers:{'X-Frame-Ref':'forbidden-setup-frame'},
  body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==','base64')}));
 await page.route('**/api/lab/v1/operator-intent',route=>{intent=route.request().postDataJSON();return route.fulfill({json:{intent_token:'fixture-only'}});});
 await page.route('**/api/lab/v1/chat',route=>route.fulfill({contentType:'application/x-ndjson',body:'{"type":"answer","text":"Technical UI fixture."}\n'}));
 await devIndex(page,request);await page.addInitScript(()=>localStorage.setItem('homebrain-session','captured-view-fixture'));await page.goto('/lab');
 await page.getByRole('button',{name:'Resume current attempt',exact:true}).click();
 const details=page.locator('.captured-setup-views');await expect(details).toBeVisible();await expect(details).not.toHaveAttribute('open','');
 await details.locator('summary').click();await expect(details.getByText(/Historical capture from an earlier Homebrain boot/)).toBeVisible();
 await expect(details.getByText('37 ms source age at capture',{exact:false})).toBeVisible();await expect(details.getByText('tank/front · No approved Tank setup image',{exact:true})).toBeVisible();
 await page.evaluate(()=>{(window as any).setupCameraSelections=0;window.addEventListener('homebrain-camera-selected',()=>{(window as any).setupCameraSelections++;});});
 await page.getByRole('img',{name:'Captured SO101 top setup reference',exact:true}).click();
 expect(await page.evaluate(()=>(window as any).setupCameraSelections)).toBe(0);
 await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();await page.getByPlaceholder('Ask about this task…').fill('Which camera am I viewing?');
 await page.getByRole('button',{name:'Send message',exact:true}).click();await expect.poll(()=>intent!==null).toBe(true);
 expect(intent.view_context.robot_id).toBe('so101');expect(intent.view_context.frame_ref).not.toBe('forbidden-setup-frame');
 session.revision=2;views.current_boot=true;await expect.poll(()=>reads).toBeGreaterThan(1);
 await expect(details.getByText('Captured reference · current boot',{exact:true})).toBeVisible();
});
