import {test,expect,type Page} from '@playwright/test';

async function say(page:Page,text:string) {
 await page.getByPlaceholder('Ask about this task…').fill(text);
 await page.getByRole('button',{name:'Send message',exact:true}).click();
}

test('slow read-only inquiry acknowledges immediately, leaves status usable and supports cancellation',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab');await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await say(page,'Inspect the approved source implementation.');
 await expect(page.locator('.assistant-message').last()).toContainText('background');
 const jobs=page.getByRole('region',{name:'Background investigations',exact:true});
 await expect(jobs.getByRole('button',{name:'Cancel investigation',exact:true})).toBeVisible();
 await say(page,'What next?');
 await expect(page.locator('.assistant-message').last()).toContainText('Open Robots');
 await jobs.getByRole('button',{name:'Cancel investigation',exact:true}).click();
 await expect(jobs.getByText('cancelled',{exact:true})).toBeVisible();
 await say(page,'Inspect another approved source procedure.');
 await expect(jobs.getByRole('button',{name:'Cancel investigation',exact:true})).toBeVisible();
 await request.post('/fixture/release-investigation');
 await expect(jobs.getByText('Nonphysical source investigation completed.',{exact:true})).toBeVisible();
 await page.reload();await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await expect(page.getByText('Nonphysical source investigation completed.',{exact:true})).toBeVisible();
 expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.body)).toEqual([]);
});
