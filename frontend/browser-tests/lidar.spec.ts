import {test,expect} from '@playwright/test';

test.beforeEach(async({page,context,request})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:'http://127.0.0.1:8097'}]);
 await page.goto('/lab');
});

test('live lidar distances, expiry and reconnect work without starting control',async({page,request},info)=>{
 const card=page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'TANK',exact:true})});
 await card.getByRole('button',{name:'Control',exact:true}).click();
 const lidar=page.getByRole('region',{name:'TANK lidar',exact:true});
 await expect(lidar.getByText('0.38 m',{exact:true})).toBeVisible();
 await lidar.getByText('Scan plot · sensor angles',{exact:true}).click();
 await expect(lidar.getByRole('img')).toBeVisible();
 await expect(lidar.getByRole('img')).toHaveCount(1);
 await page.screenshot({path:info.outputPath('nonphysical-live-lidar.png'),fullPage:true});
 await request.post('/fixture/lidar/stale');
 await expect(lidar.getByText('Stale',{exact:true})).toBeVisible();
 await expect(lidar.getByText('0.38 m',{exact:true})).toHaveCount(0);
 await expect(lidar.getByRole('img')).toHaveCount(0);
 await request.post('/fixture/lidar/offline');
 await expect(lidar.getByRole('status')).toContainText('Retrying automatically');
 await request.post('/fixture/lidar/fresh');
 await expect(lidar.getByText('0.38 m',{exact:true})).toBeVisible();
 const calls=await (await request.get('/fixture/calls')).json();
 expect(calls.filter((call:any)=>call.body)).toEqual([]);
});

test('robot selection separates Tank and both ROSMASTER lidar streams',async({page})=>{
 for(const [robot,count] of [['TANK',1],['ROSMASTER',2]] as const) {
  const card=page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})});
  await card.getByRole('button',{name:'Sensors',exact:true}).click();
  const lidar=page.getByRole('region',{name:`${robot} lidar`,exact:true});
  await expect(lidar.getByRole('img')).toHaveCount(count);
  await expect(lidar.getByText(robot==='TANK'?'0.38 m':'0.51 m',{exact:true})).toHaveCount(count);
 }
 await expect(page.getByRole('region',{name:'TANK lidar',exact:true})).toHaveCount(0);
});
