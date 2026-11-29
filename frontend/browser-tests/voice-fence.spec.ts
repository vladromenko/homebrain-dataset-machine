import {test,expect} from '@playwright/test';

test('a delayed synthetic speech transcript cannot enable after operator STOP',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.route('**/api/lab/v1/voice',route=>route.fulfill({json:{enabled:false}}));
 let release:()=>void=()=>{};
 const waiting=new Promise<void>(resolve=>{release=resolve;});
 let captured=false;
 await page.route('**/api/microphone/capture',async route=>{captured=true;await waiting;await route.fulfill({json:{text:'Enable control',source:'synthetic_test'}});});
 await page.goto('/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await page.getByLabel('Push-to-talk microphone').selectOption('homebrain');
 await page.getByRole('button',{name:'Push to talk',exact:true}).click();
 await expect.poll(()=>captured).toBe(true);
 await page.getByRole('button',{name:'STOP SO101',exact:true}).click();
 release();
 await expect(page.locator('.assistant-message').last()).toContainText(/STOP or control ownership changed|not currently available|viewed target changed/);
 const calls=await (await request.get('/fixture/calls')).json();
 expect(calls.filter((row:any)=>row.path.startsWith('/api/teleoperation/start'))).toHaveLength(1);
 expect((await (await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});
