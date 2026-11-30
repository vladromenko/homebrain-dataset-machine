import {test,expect} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab');
});

test('Tank camera requires an explicit preview click and does not infer a frame from active startup',async({page,request})=>{
 const calls:any[]=[];let connected=false;
 await page.route('**/api/lab/v1/tank/preview',route=>{
  calls.push({method:route.request().method(),body:route.request().postDataJSON()});
  return route.fulfill({json:{requested:true,active:true,connected,frame_age_ms:connected?25:null,armed:false,hardware_open:false}});
 });
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'TANK',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 const connect=page.getByRole('button',{name:'Connect Tank camera',exact:true});
 await expect(connect).toBeEnabled();expect(calls).toEqual([]);
 await connect.click();await expect(page.getByRole('status')).toContainText('Tank camera preview requested. Live view shows native frame freshness.');
 expect(calls).toEqual([{method:'POST',body:{}}]);
 connected=true;await connect.click();await expect(page.getByRole('status')).toContainText('Tank camera source connected. Live view shows native frame freshness.');
 expect(calls).toEqual([{method:'POST',body:{}},{method:'POST',body:{}}]);
 const native=await(await request.get('/fixture/native-state')).json();expect(native.controlled).toBe(false);
 const effects=await(await request.get('/fixture/calls')).json();expect(effects.filter((row:any)=>row.body)).toEqual([]);
});

test('Tank preview reports native errors without enabling or stopping control',async({page,request})=>{
 await page.route('**/api/lab/v1/tank/preview',route=>route.fulfill({status:409,json:{detail:'Native camera ownership must be reconciled'}}));
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'TANK',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 const connect=page.getByRole('button',{name:'Connect Tank camera',exact:true});await connect.click();
 await expect(page.getByRole('status')).toContainText('Native camera ownership must be reconciled');await expect(connect).toBeEnabled();
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 const effects=await(await request.get('/fixture/calls')).json();expect(effects.filter((row:any)=>row.body)).toEqual([]);
});
