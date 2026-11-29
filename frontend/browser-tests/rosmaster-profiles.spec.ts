import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.addInitScript(()=>{
  const Original=window.WebSocket;
  (window as any).WebSocket=class extends Original {
   constructor(url:string,protocols?:string|string[]){super(url,protocols);if(url.includes('/control/'))(window as any).fixtureSocket=this;}
  };
  const pad={mapping:'standard',axes:[0,0,0,0],buttons:Array.from({length:16},()=>({pressed:false,value:0}))};
  (window as any).fixturePad=pad;Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
 });
});

async function start(page:Page) {
 await page.goto('/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'ROSMASTER',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
}

async function profile(page:Page,value:string) {
 await page.evaluate(session_profile=>(window as any).fixtureSocket.dispatchEvent(new MessageEvent('message',
  {data:JSON.stringify({kind:'native_status',data:{session_profile,arm_mode:'cartesian',enabled:true}})})),value);
}

async function inputs(request:APIRequestContext) {
 return (await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.path==='fixture-ws/rosmaster'&&Array.isArray(row.body?.drive));
}

test('ROSMASTER profiles disable unsupported controls and clear held keyboard/touch channels without replay',async({page,request})=>{
 await start(page);await profile(page,'rosmaster_manual');
 const base=page.getByRole('button',{name:'Hold to move forward',exact:true});
 const arm=page.getByRole('button',{name:'Hold to move arm forward',exact:true});
 await expect(base).toBeEnabled();await expect(arm).toBeEnabled();
 await page.keyboard.down('KeyW');await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive[0]).toBe(1);
 await profile(page,'rosmaster_pick_place');await expect(base).toBeDisabled();await expect(arm).toBeEnabled();
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive).toEqual([0,0,0]);
 await profile(page,'rosmaster_manual');await expect(base).toBeEnabled();
 await page.waitForTimeout(250);expect((await inputs(request)).at(-1)?.body.drive).toEqual([0,0,0]);
 await page.keyboard.up('KeyW');await page.keyboard.down('KeyW');
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive[0]).toBe(1);await page.keyboard.up('KeyW');
 await arm.scrollIntoViewIfNeeded();const box=(await arm.boundingBox())!;
 await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.arm[0]).toBe(1);
 await profile(page,'rosmaster_dock');await expect(arm).toBeDisabled();await expect(base).toBeEnabled();
 await expect(page.getByRole('button',{name:'Enable mirror',exact:true})).toBeDisabled();
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.arm).toEqual([0,0,0]);
 await profile(page,'rosmaster_manual');await expect(arm).toBeEnabled();
 await page.waitForTimeout(250);expect((await inputs(request)).at(-1)?.body.arm).toEqual([0,0,0]);
 await page.mouse.up();
});

test('ROSMASTER selected recording profile masks the base while native profile readback catches up',async({page,request})=>{
 await start(page);await profile(page,'rosmaster_manual');
 await page.keyboard.down('KeyW');await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive[0]).toBe(1);
 await page.getByRole('region',{name:'ROSMASTER physical control'}).getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('button',{name:'Finish recording',exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Hold to move forward',exact:true})).toBeDisabled();
 await expect(page.getByRole('button',{name:'Hold to move arm forward',exact:true})).toBeEnabled();
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive).toEqual([0,0,0]);
 await page.keyboard.up('KeyW');
 await page.getByRole('button',{name:'Stop control',exact:true}).click();
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});

test('ROSMASTER gamepad requires neutral after profile changes, masks presets and retains B STOP',async({page,request})=>{
 await start(page);await profile(page,'rosmaster_manual');await page.waitForTimeout(160);
 await page.evaluate(()=>{(window as any).fixturePad.axes[1]=-.6;});
 await expect.poll(async()=>(await inputs(request)).at(-1)?.body.drive[0]).toBe(.6);
 await profile(page,'rosmaster_dock');await page.waitForTimeout(250);
 expect((await inputs(request)).at(-1)?.body.drive).toEqual([0,0,0]);
 await page.evaluate(()=>{(window as any).fixturePad.axes[1]=0;});await page.waitForTimeout(160);
 await page.evaluate(()=>{const p=(window as any).fixturePad;p.axes[3]=-.5;p.buttons[0].pressed=true;});
 await page.waitForTimeout(250);expect((await inputs(request)).at(-1)?.body.arm).toEqual([0,0,0]);
 const calls=await(await request.get('/fixture/calls')).json();
 expect(calls.filter((row:any)=>row.path==='fixture-ws/rosmaster'&&row.body?.action==='preset')).toEqual([]);
 await page.evaluate(()=>{(window as any).fixturePad.buttons[1].pressed=true;});
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});
