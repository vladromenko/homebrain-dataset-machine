import {test,expect} from '@playwright/test';

const identifier='a'.repeat(32);
test.beforeEach(async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.route('**/api/lab/v1/replays',route=>route.fulfill({json:{captures:[{id:identifier,phase:'complete',
  domain:'REAL',kind:'diagnostic_rosbag',requested_seconds:30,training_eligible:false}]}}));
});

test('rejected replay preparation retains its409 reason without polling or automatic retry',async({page})=>{
 let starts=0,polls=0;
 const message='Native MCAP bag contains missing or undeclared storage files';
 await page.route(`**/api/lab/v1/replays/${identifier}`,route=>{
  if(route.request().method()==='POST'){starts++;return route.fulfill({status:409,json:{detail:message}});}
  polls++;return route.fulfill({json:{state:'not_requested'}});
 });
 await page.goto('/lab');await page.locator('.robot-entry').last().getByRole('button',{name:'Sensors',exact:true}).click();
 await page.getByRole('button',{name:'Open replay',exact:true}).click();
 await expect(page.getByText('Error: '+message,{exact:true})).toBeVisible();await page.waitForTimeout(3300);
 await expect(page.getByText('Error: '+message,{exact:true})).toBeVisible();expect(starts).toBe(1);expect(polls).toBe(0);
 await expect(page.getByText('Preparing synchronized local replay…',{exact:true})).toHaveCount(0);
});

test('only an accepted pending replay job is polled and its terminal error is retained',async({page})=>{
 let starts=0,polls=0;
 const message='Native replay importer rejected the saved chunk; raw artifacts retained';
 await page.route(`**/api/lab/v1/replays/${identifier}`,route=>{
  if(route.request().method()==='POST'){starts++;return route.fulfill({json:{id:identifier,state:'pending'}});}
  polls++;return route.fulfill({json:{id:identifier,state:'failed',message}});
 });
 await page.goto('/lab');await page.locator('.robot-entry').last().getByRole('button',{name:'Sensors',exact:true}).click();
 await page.getByRole('button',{name:'Open replay',exact:true}).click();
 await expect(page.getByText(message,{exact:true})).toBeVisible();await page.waitForTimeout(3300);
 await expect(page.getByText(message,{exact:true})).toBeVisible();expect(starts).toBe(1);expect(polls).toBe(1);
});
