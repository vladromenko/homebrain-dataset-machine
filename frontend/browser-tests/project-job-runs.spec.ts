import {test,expect,type Page} from '@playwright/test';

const paused='native-motor-0123456789ab',running='native-motor-abcdef012345',corpus='a'.repeat(64);

async function jobRoutes(page:Page,session:any,sent:any[]) {
 const recipe={id:'native-act-fit-v1',model:'ACT',purpose:'Native motor learning',source:'hardware',data:'Admitted fixtures',status:'requires_admitted_data',updates_cap:5000,wall_seconds_cap:7200};
 await page.route('**/api/lab/v1/project-jobs**',async route=>{
  const request=route.request(),path=new URL(request.url()).pathname;
  let result:any={recipes:[recipe],operations:[],recipe_eligibility:{[recipe.id]:{eligible:true,corpus_sha256:corpus,train_source_groups:10,validation_source_groups:2}}};
  if(path.endsWith('/runs'))result={runs:[{run_id:paused,recipe_id:recipe.id,corpus_sha256:corpus,resumable:true,status:'paused_at_requested_boundary',progress:{optimizer_updates:2,total_update_budget:5000}},
   {run_id:running,recipe_id:recipe.id,corpus_sha256:corpus,resumable:false,status:'running',progress:{optimizer_updates:3}}]};
  else if(path.endsWith('/cancel')){sent.push({action:'cancel',path});result={status:'cancellation_requested',meaning:'The mocked worker stops after its bounded step'};}
  else if(request.method()==='POST') {
   const body=request.postDataJSON();sent.push(body);
   result=path.endsWith('/review')?{review:body,session}:{status:'pending',message:'Technical mocked submission; no worker',operation_id:'fixture-operation'};
  }
  await route.fulfill({json:result});
 });
}

for(const viewport of [{width:1440,height:900},{width:390,height:844}]) {
 test(`owned job review resume and immediate cancel at ${viewport.width}px`,async({page,context,request,baseURL})=>{
  await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
  const session=await(await request.post('/api/lab/v1/select',{data:{project_id:'demonstrations',task_id:'so101-placement'}})).json();
  const sent:any[]=[];await jobRoutes(page,session,sent);await page.setViewportSize(viewport);await page.goto('/lab');
  await page.locator('.sidebar').getByRole('button',{name:'Jobs',exact:true}).click();
  const active=page.locator('.task-row').filter({has:page.getByRole('heading',{name:running,exact:true})});
  await active.getByRole('button',{name:'Cancel job',exact:true}).click();
  await expect(page.getByText(new RegExp(`${running}: cancellation_requested`))).toBeVisible();
  const saved=page.locator('.task-row').filter({has:page.getByRole('heading',{name:paused,exact:true})});
  await saved.getByRole('button',{name:'Review resume',exact:true}).click();
  await expect(page.getByText(/Completed updates and elapsed time remain charged/)).toBeVisible();
  await page.getByRole('button',{name:'Resume reviewed job',exact:true}).click();
  expect(sent.filter(row=>row.resume_run_id===paused)).toHaveLength(2);
  expect(sent.filter(row=>row.resume_run_id===paused).map(row=>row.idempotency_key)[0]).toBe(sent.at(-1).idempotency_key);
  expect((await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.body)).toEqual([]);
 });
}
