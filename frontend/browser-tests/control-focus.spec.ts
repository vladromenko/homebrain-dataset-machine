import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

async function windowState(page:Page,session:string,focused=true,hidden=false) {
 await page.addInitScript(({session,focused,hidden})=>{
  localStorage.setItem('homebrain-control-session',session);
  const state={focused,hidden};(window as any).fixtureFocus=state;
  Object.defineProperty(document,'hasFocus',{configurable:true,value:()=>state.focused});
  Object.defineProperty(document,'hidden',{configurable:true,get:()=>state.hidden});
  const Original=window.WebSocket;const sockets:any[]=[];(window as any).fixtureSockets=sockets;
  (window as any).WebSocket=class extends Original {
   constructor(url:string,protocols?:string|string[]){super(url,protocols);if(url.includes('/control/'))sockets.push(this);}
  };
 },{session,focused,hidden});
}

async function focus(page:Page,focused:boolean,hidden=false) {
 await page.evaluate(next=>{
  Object.assign((window as any).fixtureFocus,next);
  window.dispatchEvent(new Event(next.focused?'focus':'blur'));
  document.dispatchEvent(new Event('visibilitychange'));
 },{focused,hidden});
}

const attempts=(page:Page)=>page.evaluate(()=>(window as any).fixtureSockets.length);
const calls=async(request:APIRequestContext)=>(await(await request.get('/fixture/calls')).json());
const starts=async(request:APIRequestContext)=>(await calls(request)).filter((row:any)=>row.path.includes('/api/teleoperation/start'));
const connected=(page:Page)=>page.getByText('Direct native input connected',{exact:true});

test.beforeEach(async({context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
});

test('unfocused and hidden retained tabs cannot starve the focused native control socket',async({page,context,request})=>{
 const session=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'so101'}})).json();
 const background=await context.newPage();await windowState(background,session.session_id,false);
 await background.goto('/lab');await windowState(page,session.session_id);await page.goto('/lab');
 await expect(connected(page)).toBeVisible();await page.waitForTimeout(2200);
 expect(await attempts(background)).toBe(0);expect(await attempts(page)).toBe(1);
 await focus(background,false,true);await page.waitForTimeout(200);expect(await attempts(background)).toBe(0);
 await focus(page,false);await expect(connected(page)).toBeHidden();
 await focus(background,true);await expect(connected(background)).toBeVisible();await background.waitForTimeout(2200);
 expect(await attempts(page)).toBe(1);expect(await attempts(background)).toBe(1);
 expect(await starts(request)).toEqual([]);
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 await background.close();
});

test('focus loss clears held manual input and reconnect requires another explicit native Start',async({page,request})=>{
 const session=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'so101'}})).json();
 await windowState(page,session.session_id);await page.goto('/lab');await expect(connected(page)).toBeVisible();
 await page.getByLabel('SO101 input mode',{exact:true}).selectOption('manual');
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();await page.keyboard.down('KeyQ');
 const packets=async()=>(await calls(request)).filter((row:any)=>row.path==='/api/lab/manual/input');
 await expect.poll(async()=>Object.keys((await packets()).at(-1)?.body.velocities||{}).length).toBe(1);
 const started=(await starts(request)).length;await focus(page,false,true);
 await expect(connected(page)).toBeHidden();
 await expect.poll(async()=>(await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 await expect.poll(async()=>(await packets()).at(-1)?.body.velocities).toEqual({});
 await page.waitForTimeout(2200);expect(await attempts(page)).toBe(1);
 await focus(page,true);await expect(connected(page)).toBeVisible();await page.waitForTimeout(250);
 expect(await attempts(page)).toBe(2);expect((await starts(request)).length).toBe(started);
 expect((await(await request.get('/fixture/native-state')).json()).controlled).toBe(false);
 expect((await packets()).at(-1)?.body.velocities).toEqual({});await page.keyboard.up('KeyQ');
});

test('a queued reconnect cannot reacquire the control channel after window blur',async({page,request})=>{
 const session=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'so101'}})).json();
 await windowState(page,session.session_id);await page.goto('/lab');await expect(connected(page)).toBeVisible();
 await page.evaluate(()=>(window as any).fixtureSockets[0].close());await expect(connected(page)).toBeHidden();
 await focus(page,false);await page.waitForTimeout(2200);expect(await attempts(page)).toBe(1);
 await focus(page,true);await expect(connected(page)).toBeVisible();expect(await attempts(page)).toBe(2);
 expect(await starts(request)).toEqual([]);
});

test('focus return preserves explicit screen handoff until Reconnect controls is pressed',async({page,request})=>{
 const session=await(await request.post('/api/lab/v1/control-sessions',{data:{robot_id:'so101'}})).json();
 await windowState(page,session.session_id);await page.goto('/lab');await expect(connected(page)).toBeVisible();
 await page.getByRole('button',{name:'Release to another screen',exact:true}).click();
 const reconnect=page.getByRole('button',{name:'Reconnect controls',exact:true});await expect(reconnect).toBeVisible();
 await focus(page,false);await focus(page,true);await page.waitForTimeout(2200);
 expect(await attempts(page)).toBe(1);await expect(reconnect).toBeVisible();
 await reconnect.click();await expect(connected(page)).toBeVisible();expect(await attempts(page)).toBe(2);
 expect(await starts(request)).toEqual([]);
});
