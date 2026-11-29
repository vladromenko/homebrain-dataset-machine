import {test,expect,type Page} from '@playwright/test';

test.beforeEach(async({context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
});

async function startRobot(page:Page,robot:string) {
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();await expect(page.getByText('Control running',{exact:true})).toBeVisible();
}

for(const viewport of [{width:1440,height:900},{width:1024,height:768},{width:768,height:1024},{width:390,height:844}]) {
 test(`built routes fit ${viewport.width}x${viewport.height} with all robot input routes and retained save`,async({page,request},info)=>{
  await page.setViewportSize(viewport);await page.goto('/lab');
  for(const robot of ['SO101','ROSMASTER','TANK']) {
   await startRobot(page,robot);
   await expect(page.getByRole('button',{name:`STOP ${robot}`,exact:true})).toBeInViewport();
   await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
   if(robot==='SO101') {
    await expect(page.getByLabel('SO101 input mode')).toHaveValue('manual');await expect(page.locator('.joint-row')).toHaveCount(6);
    await page.getByRole('region',{name:'SO101 physical control'}).getByRole('button',{name:'Record',exact:true}).click();
    await page.getByRole('button',{name:'Finish recording',exact:true}).click();
    await expect(page.getByRole('button',{name:'Confirm outcome',exact:true})).toBeVisible({timeout:15000});
    await page.getByRole('button',{name:'Confirm outcome',exact:true}).click();
    await expect(page.getByRole('button',{name:'Next task',exact:true})).toBeVisible();
    await page.screenshot({path:info.outputPath('nonphysical-responsive-review.png'),fullPage:true});
   }else {await expect(page.getByRole('button',{name:'Hold to move forward',exact:true})).toBeVisible();await page.getByRole('button',{name:'Stop control',exact:true}).click();}
  }
  const calls=await(await request.get('/fixture/calls')).json();
  expect(calls.filter((row:any)=>row.path==='/api/datasets'&&row.body)).toHaveLength(1);
 });
}

test('SO101 two touch pointers release independently and hiding clears held input',async({page,context,request})=>{
 await page.setViewportSize({width:768,height:1024});await page.goto('/lab');await startRobot(page,'SO101');
 const rows=page.locator('.joint-row');await rows.nth(0).scrollIntoViewIfNeeded();
 const first=await rows.nth(0).getByRole('button').last().boundingBox(),second=await rows.nth(1).getByRole('button').last().boundingBox();
 const cdp=await context.newCDPSession(page);
 const a={x:first!.x+first!.width/2,y:first!.y+first!.height/2,id:1},b={x:second!.x+second!.width/2,y:second!.y+second!.height/2,id:2};
 await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[a,b]});
 const packets=async()=>((await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.path==='/api/lab/manual/input'));
 await expect.poll(async()=>Object.keys((await packets()).at(-1)?.body.velocities||{}).length).toBe(2);
 await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[b]});
 await expect.poll(async()=>Object.keys((await packets()).at(-1)?.body.velocities||{}).length).toBe(1);
 await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});
 await expect.poll(async()=>Object.keys((await packets()).at(-1)?.body.velocities||{}).length).toBe(0);
 await page.keyboard.down('KeyQ');await expect.poll(async()=>Object.keys((await packets()).at(-1)?.body.velocities||{}).length).toBe(1);
 await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
 await expect.poll(async()=>((await packets()).at(-1)?.body.velocities||{})).toEqual({});
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});

test('explicit screen handoff closes ownership and requires reconnect without re-enable',async({page,request})=>{
 await page.goto('/lab');await startRobot(page,'SO101');
 await page.getByRole('button',{name:'Release to another screen',exact:true}).click();
 await expect(page.getByRole('button',{name:'Reconnect controls',exact:true})).toBeVisible();
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 await page.waitForTimeout(2200);await expect(page.getByRole('button',{name:'Reconnect controls',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Reconnect controls',exact:true}).click();
 await expect(page.getByText('Direct native input connected',{exact:true})).toBeVisible();
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});

test('leader remains explicitly selectable and manual buttons stay absent in that mode',async({page,request})=>{
 await page.goto('/lab');await page.locator('.robot-entry').first().getByRole('button',{name:'Control',exact:true}).click();
 await page.getByLabel('SO101 input mode').selectOption('leader');await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();await expect(page.locator('.joint-row')).toHaveCount(0);
 const calls=await(await request.get('/fixture/calls')).json();expect(calls.some((row:any)=>row.path.includes('input_mode=leader'))).toBe(true);
});

test('SO101 gamepad requires neutral before moving and disconnect releases native control',async({page,request})=>{
 await page.addInitScript(()=>{
  const pad={mapping:'standard',axes:[.6,0,0,0],buttons:Array.from({length:16},()=>({pressed:false,value:0}))};
  (window as any).fixturePad=pad;Object.defineProperty(navigator,'getGamepads',{value:()=>[pad]});
 });
 await page.goto('/lab');await startRobot(page,'SO101');
 const packets=async()=>((await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.path==='/api/lab/manual/input'));
 await page.waitForTimeout(300);expect((await packets()).filter((row:any)=>Object.values(row.body.velocities).some(value=>value!==0))).toEqual([]);
 await page.evaluate(()=>{(window as any).fixturePad.axes[0]=0;});await page.waitForTimeout(160);
 await page.evaluate(()=>{(window as any).fixturePad.axes[0]=.6;});
 await expect.poll(async()=>Object.values((await packets()).at(-1)?.body.velocities||{})).toContain(.6);
 await page.evaluate(()=>window.dispatchEvent(new Event('gamepaddisconnected')));
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
});

test('station built screen at 1024x600 stays passive and uses native cameras',async({page,request})=>{
 await page.setViewportSize({width:1024,height:600});const sockets:string[]=[];page.on('websocket',socket=>sockets.push(socket.url()));
 await page.route('**/station',route=>route.fulfill({contentType:'text/html',path:'../homebrain/static/lab/index.html'}));
 await page.goto('/station');await expect(page.getByRole('main',{name:'Homebrain station observer'})).toBeVisible();
 await expect(page.getByRole('button',{name:'STOP SO101',exact:true})).toBeInViewport();
 await expect(page.locator('.station-cameras .camera-tile')).toHaveCount(2);
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.documentElement.scrollHeight<=innerHeight+1)).toBe(true);
 expect(sockets).toEqual([]);const calls=await(await request.get('/fixture/calls')).json();expect(calls.some((row:any)=>row.body&&row.path.includes('/start'))).toBe(false);
});

for(const method of ['keyboard','pointer']) {
 test(`native rearm clears held ${method} and waits for a new press`,async({page,request})=>{
  await page.goto('/lab');await startRobot(page,'SO101');
  const button=page.locator('.joint-row').first().getByRole('button').last();
  const packets=async()=>((await(await request.get('/fixture/calls')).json()).filter((row:any)=>row.path==='/api/lab/manual/input'));
  const moves=async()=>(await packets()).filter((row:any)=>row.accepted===true&&Object.values(row.body.velocities).some(value=>value!==0)).length;
  if(method==='keyboard')await page.keyboard.down('KeyQ');else {await button.hover();await page.mouse.down();}
  await expect.poll(moves).toBeGreaterThan(0);
  await request.post('/fixture/manual-rearm');
  await expect.poll(async()=>(await packets()).at(-1)?.body.velocities).toEqual({});
  if(method==='pointer')await expect(button).toHaveAttribute('aria-pressed','false');
  const stopped=await moves();if(method==='keyboard')await page.keyboard.down('KeyQ');
  await page.waitForTimeout(240);expect(await moves()).toBe(stopped);
  if(method==='keyboard'){await page.keyboard.up('KeyQ');await page.keyboard.down('KeyQ');}
  else {await page.mouse.up();await button.hover();await page.mouse.down();}
  await expect.poll(moves).toBeGreaterThan(stopped);
  if(method==='keyboard')await page.keyboard.up('KeyQ');else await page.mouse.up();
  await page.getByRole('button',{name:'Stop control',exact:true}).click();
 });
}
