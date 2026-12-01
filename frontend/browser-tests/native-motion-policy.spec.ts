import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

const calls=async(request:APIRequestContext)=>(await(await request.get('/fixture/calls')).json());
const inputs=async(request:APIRequestContext)=>(await calls(request)).filter((row:any)=>row.path==='fixture-ws/rosmaster'&&row.body.drive);
const moving=(rows:any[])=>rows.filter(row=>row.body.drive.some((value:number)=>value!==0));
const sockets=(page:Page)=>page.evaluate(()=>(window as any).fixtureSockets.length);

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.addInitScript(()=>{
  const Original=window.WebSocket;const sockets:any[]=[];(window as any).fixtureSockets=sockets;
  (window as any).WebSocket=class extends Original {
   constructor(url:string,protocols?:string|string[]){super(url,protocols);if(url.includes('/control/')){
    const socket=sockets.push(this);this.addEventListener('message',event=>{const packet=JSON.parse(String(event.data));
     if(packet.kind==='native_status')(window as any).fixtureNativePacket={socket,data:packet.data};});}}
  };
 });
});

test('native release updates charging UI and reconnects only a socket without config edit or restart',async({page,request})=>{
 const session=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'rosmaster'}})).json();
 await page.addInitScript(id=>localStorage.setItem('homebrain-control-session',id),session.session_id);
 await request.post('/fixture/motion-policy/rosmaster/charging');await page.goto('/lab');
 const start=page.getByRole('button',{name:'Start control',exact:true});await expect(start).toBeDisabled();
 await expect(page.getByText(/Charging: physical motion inhibited/).first()).toBeVisible();
 await request.post('/fixture/motion-policy/rosmaster/released');await expect(start).toBeEnabled();
 await expect.poll(()=>sockets(page)).toBeGreaterThanOrEqual(2);
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 expect((await calls(request)).filter((row:any)=>row.path==='fixture-ws/rosmaster'&&row.body.action==='enable')).toHaveLength(0);
 await start.click();await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(true);
});

test('held keyboard input cannot replay through charge and release or after explicit re-enable',async({page,request})=>{
 await page.goto('/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'ROSMASTER',exact:true})})
  .getByRole('button',{name:'Control',exact:true}).click();
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 await page.keyboard.down('KeyW');await expect.poll(async()=>moving(await inputs(request)).length).toBeGreaterThan(0);
 await request.post('/fixture/motion-policy/rosmaster/charging');
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 await expect(page.getByText(/Charging: physical motion inhibited/).first()).toBeVisible();
 await expect.poll(()=>sockets(page)).toBeGreaterThanOrEqual(2);
 await request.post('/fixture/motion-policy/rosmaster/released');
 await expect.poll(()=>sockets(page)).toBeGreaterThanOrEqual(3);
 await expect.poll(()=>page.evaluate(()=>(window as any).fixtureNativePacket?.data?.session_profile)).toBe('rosmaster_manual');
 await expect.poll(()=>page.evaluate(()=>(window as any).fixtureNativePacket?.socket||0)).toBeGreaterThanOrEqual(3);
 const start=page.getByRole('button',{name:'Start control',exact:true});await expect(start).toBeEnabled();
 const before=(await inputs(request)).length;await page.keyboard.down('KeyW');await page.waitForTimeout(250);
 expect(moving((await inputs(request)).slice(before))).toHaveLength(0);
 await start.click();await expect(page.getByText('Control running',{exact:true})).toBeVisible();await page.waitForTimeout(250);
 expect(moving((await inputs(request)).slice(before))).toHaveLength(0);
 await page.keyboard.up('KeyW');await page.keyboard.down('KeyW');
 await expect.poll(async()=>moving((await inputs(request)).slice(before)).length).toBeGreaterThan(0);await page.keyboard.up('KeyW');
});

test('unavailable native policy blocks mobile motion while stationary capture and SO101 remain available',async({page,request})=>{
 await request.post('/fixture/motion-policy/rosmaster/unavailable');await page.goto('/lab');
 const ros=page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'ROSMASTER',exact:true})});
 await ros.getByRole('button',{name:'Control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Start control',exact:true})).toBeDisabled();
 await expect(page.getByText(/native motion policy is unavailable/).first()).toBeVisible();
 await ros.getByRole('button',{name:'Record',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Stationary technical recording',exact:true})).toBeVisible();
 await page.getByLabel('Sensor recording actor').selectOption('codex_agent');await page.getByRole('button',{name:'Record sensors',exact:true}).click();
 await expect(page.getByText(/Existing native observation capture started/)).toBeVisible();
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})})
  .getByRole('button',{name:'Control',exact:true}).click();
 await expect(page.getByRole('button',{name:'Start control',exact:true})).toBeEnabled();
 expect((await calls(request)).filter((row:any)=>row.body&&/teleoperation\/start|fixture-ws/.test(row.path))).toHaveLength(0);
});
