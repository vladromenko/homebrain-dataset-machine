import {test,expect,type Page,type APIRequestContext} from '@playwright/test';

test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.addInitScript(()=>{
  document.addEventListener('mousedown',event=>{if((event.target as Element).closest('button'))event.preventDefault();},true);
  const Original=window.WebSocket;
  (window as any).WebSocket=class extends Original {
   constructor(url:string,protocols?:string|string[]){super(url,protocols);if(url.includes('/control/'))(window as any).fixtureSocket=this;}
  };
 });
});

async function open(page:Page,robot:string) {
 await page.goto('/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})})
  .getByRole('button',{name:'Control',exact:true}).click();
}

const calls=async(request:APIRequestContext)=>(await(await request.get('/fixture/calls')).json());
const manualMoves=async(request:APIRequestContext)=>(await calls(request)).filter((row:any)=>
 row.path==='/api/lab/manual/input'&&Object.values(row.body.velocities).some(value=>Number(value)!==0));

test('explicit Start and joint press release retained editor focus while ordinary typing stays protected',async({page,request})=>{
 await open(page,'SO101');const mode=page.getByLabel('SO101 input mode',{exact:true});
 await mode.selectOption('manual');await mode.focus();await expect(mode).toBeFocused();
 await page.evaluate(()=>{const input=document.createElement('input');input.ariaLabel='Fixture retained Start editor';document.body.append(input);input.focus();});
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();await expect(page.getByLabel('Fixture retained Start editor')).not.toBeFocused();
 await page.keyboard.down('KeyQ');await expect.poll(async()=>(await manualMoves(request)).length).toBeGreaterThan(0);
 await page.keyboard.up('KeyQ');
 await page.getByLabel('Recording dataset',{exact:true}).selectOption('new');
 const name=page.getByLabel('Dataset name',{exact:true});await name.focus();const before=(await manualMoves(request)).length;
 await page.keyboard.type('qq');await page.waitForTimeout(200);await expect(name).toHaveValue('qq');
 expect((await manualMoves(request)).length).toBe(before);
 const jog=page.locator('.joint-row').first().getByRole('button').last();await jog.scrollIntoViewIfNeeded();
 await jog.hover();await page.mouse.down();await expect.poll(async()=>(await manualMoves(request)).length).toBeGreaterThan(before);
 await expect(name).not.toBeFocused();await page.mouse.up();
});

test('a modal editor retains focus and cannot initiate joint movement',async({page,request})=>{
 await open(page,'SO101');await page.getByLabel('SO101 input mode',{exact:true}).selectOption('manual');
 await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 await page.evaluate(()=>{const dialog=document.createElement('div');dialog.role='dialog';
  dialog.innerHTML='<input aria-label="Fixture modal editor">';document.body.append(dialog);dialog.querySelector('input')!.focus();});
 const before=(await manualMoves(request)).length;
 const jog=page.locator('.joint-row').first().getByRole('button').last();await jog.scrollIntoViewIfNeeded();await jog.hover();
 await page.mouse.down();await page.waitForTimeout(200);await page.mouse.up();
 await expect(page.getByLabel('Fixture modal editor')).toBeFocused();expect((await manualMoves(request)).length).toBe(before);
});

test('explicit ROS native action releases an editor and preserves native keyboard mapping',async({page,request})=>{
 await open(page,'ROSMASTER');await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 await page.evaluate(()=>{const input=document.createElement('input');input.ariaLabel='Fixture retained editor';document.body.append(input);input.focus();});
 const inputs=async()=>(await calls(request)).filter((row:any)=>row.path==='fixture-ws/rosmaster'&&row.body.drive);
 await page.keyboard.press('KeyW');await page.waitForTimeout(200);expect((await inputs()).at(-1)?.body.drive).toEqual([0,0,0]);
 await page.getByRole('button',{name:'Joint arm',exact:true}).click();await expect(page.getByLabel('Fixture retained editor')).not.toBeFocused();
 await expect.poll(async()=>(await calls(request)).some((row:any)=>row.path==='fixture-ws/rosmaster'&&row.body.action==='arm_mode'&&row.body.mode==='joint')).toBe(true);
 await page.keyboard.down('KeyW');await expect.poll(async()=>(await inputs()).at(-1)?.body.drive).toEqual([1,0,0]);await page.keyboard.up('KeyW');
});

test('ROS reasons retain native values and omit foreign or disconnected status',async({page})=>{
 await open(page,'ROSMASTER');await page.getByRole('button',{name:'Start control',exact:true}).click();
 await expect(page.getByText('Control running',{exact:true})).toBeVisible();
 const panel=page.locator('dl[aria-label="ROSMASTER native status"]');
 const packet={robot_id:'rosmaster',session_profile:'rosmaster_manual',arm_mode:'cartesian',notice:'Native operator status',
  guard:['translate',-.05825],jog_blocked:'arm tracking error; release controls',mirror:{blocked:'stream/feedback lost; enable mirror again after recovery'}};
 const send=(data:any)=>page.evaluate(data=>(window as any).fixtureSocket.dispatchEvent(new MessageEvent('message',
  {data:JSON.stringify({kind:'native_status',data})})),data);
 await send(packet);await expect(panel).toBeVisible();await expect(panel).toContainText('Native operator status');
 await expect(panel).toContainText('["translate",-0.05825]');await expect(panel).toContainText(packet.jog_blocked);
 await expect(panel).toContainText(packet.mirror.blocked);expect(await panel.getAttribute('role')).not.toBe('alert');
 await send({...packet,robot_id:'tank',notice:'Foreign robot notice'});await expect(panel).toHaveCount(0);
 await send({...packet,guard:null,jog_blocked:null,mirror:{blocked:null},notice:'Native ready'});
 await expect(panel).toContainText('Native ready');await expect(panel).not.toContainText('Native guard');
 await page.evaluate(()=>(window as any).fixtureSocket.close());await expect(panel).toHaveCount(0);
});
