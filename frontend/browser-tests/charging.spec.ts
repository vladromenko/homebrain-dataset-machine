import {test,expect} from '@playwright/test';

for(const robot of ['ROSMASTER','TANK']){
 test(`${robot} charging keeps motion disabled and routes Record to technical sensors`,async({page,context,request,baseURL})=>{
  await request.post('/fixture/reset');await request.post('/fixture/charging');
  await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
  const errors:string[]=[];page.on('pageerror',error=>errors.push(String(error)));
  page.on('response',response=>{if(response.status()>=500)errors.push(new URL(response.url()).pathname);});
  await page.goto('/lab');
  const card=page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})});
  await card.getByRole('button',{name:'Control',exact:true}).click();
  await expect(page.getByRole('button',{name:'Start control',exact:true})).toBeDisabled();
  await expect(page.getByRole('button',{name:'Hold to move forward',exact:true})).toBeDisabled();
  await expect(page.getByText(/is charging. Physical motion is inhibited/).first()).toBeVisible();
  await card.getByRole('button',{name:'Record',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Stationary technical recording',exact:true})).toBeVisible();
  await expect(page.getByLabel('Sensor recording duration')).toHaveValue('15');
  await page.getByLabel('Sensor recording actor').selectOption('codex_agent');
  await page.getByRole('button',{name:'Record sensors',exact:true}).click();
  await expect(page.getByText(/Existing native observation capture started/)).toBeVisible();
  const calls=await(await request.get('/fixture/calls')).json();
  expect(calls.filter((row:any)=>row.body&&(/teleoperation\/start|record\/start|record_start|fixture-ws/.test(row.path)))).toHaveLength(0);
  const capture=calls.find((row:any)=>row.path==='/api/lab/observation/capture');
  expect(capture.body).toEqual({seconds:15,actor:'codex_agent'});
  expect(errors).toEqual([]);
 });
}
