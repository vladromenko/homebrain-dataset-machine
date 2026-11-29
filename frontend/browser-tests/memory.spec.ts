import {test,expect,type Page} from '@playwright/test';

async function say(page:Page,text:string) {
 await page.getByPlaceholder('Ask about this task…').fill(text);
 await page.getByRole('button',{name:'Send message',exact:true}).click();
}

test('explicit notes persist through reload and support correction and removal',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 await page.goto('/lab');
 await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await say(page,'Remember that I prefer short English replies.');
 await expect(page.locator('.assistant-message').last()).toContainText('Saved note');
 const id=(await (await request.get('/fixture/memories')).json())[0].id;
 await page.reload();
 await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await say(page,`Correct note ${id}: Use metric units in short English replies.`);
 await expect(page.locator('.assistant-message').last()).toContainText('Saved note');
 const updated=(await (await request.get('/fixture/memories')).json())[0].id;
 await say(page,`Forget note ${updated}`);
 await expect(page.locator('.assistant-message').last()).toContainText(`Forgot note ${updated}`);
 expect((await (await request.get('/fixture/memories')).json()).some((row:any)=>row.id===updated)).toBe(false);
 const calls=await (await request.get('/fixture/calls')).json();
 expect(calls.filter((call:any)=>call.body)).toEqual([]);
});
