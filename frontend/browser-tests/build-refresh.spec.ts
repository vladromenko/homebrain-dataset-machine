import {test,expect} from '@playwright/test';

test('an open workspace detects an updated build without restarting native work',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const metadata=await(await request.get('/lab-assets/build.json')).json();let updated=false;const actions:string[]=[];
 await page.route('**/api/health',route=>route.fulfill({json:{service_id:'homebrain-lab',source_commit:metadata.source_commit,
  frontend:{matches_backend:true,frontend_hash:updated?'new-build':metadata.frontend_hash,assets_verified:true}}}));
 page.on('request',value=>{if(value.method()==='POST'&&value.url().includes('/api/lab/v1/'))actions.push(new URL(value.url()).pathname);});
 await page.clock.install();await page.goto('/lab');
 await expect(page.locator('.build-status')).toContainText('Homebrain Lab · app');
 await expect(page.getByRole('button',{name:'Reload workspace',exact:true})).toHaveCount(0);
 updated=true;await page.clock.runFor(10100);
 await expect(page.getByRole('button',{name:'Reload workspace',exact:true})).toBeVisible();
 expect(actions.filter(path=>path!=='/api/lab/v1/view-context')).toEqual([]);
});
