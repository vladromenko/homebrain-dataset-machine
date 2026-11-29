import {test,expect} from '@playwright/test';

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
 await expect(page.getByLabel('SO101 input mode',{exact:true})).toHaveValue('manual');
 await expect(page.getByRole('button',{name:'Capture current station views',exact:true})).toBeEnabled();
 await expect(page.getByRole('button',{name:'Start control',exact:true})).toHaveCount(0);
 expect(selections).toBe(1);expect(actions.filter(path=>path!=='/api/lab/v1/view-context')).toEqual(['/api/lab/v1/select']);
});
