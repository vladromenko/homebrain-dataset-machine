import {test,expect,type Page} from '@playwright/test';

async function choose(page:Page,robot:string) {
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:robot,exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
}

test('viewed robot and camera scope notes while the older recording selection stays retained',async({page,context,request,baseURL})=>{
 await request.post('/fixture/reset');
 await context.addCookies([{name:'homebrain',value:'fixture-token',url:baseURL!}]);
 const saved=await (await request.post('/fixture/retained/needs_review')).json();
 await page.goto('/lab');
 await page.evaluate(id=>localStorage.setItem('homebrain-session',id),saved.session_id);await page.reload();
 await choose(page,'TANK');await page.getByRole('button',{name:'Toggle assistant',exact:true}).click();
 await expect(page.locator('.assistant-context')).toContainText('Viewing TANK · front · Robots');
 await expect(page.locator('.assistant-context')).toContainText('Retained attempt: SO101');
 await page.getByPlaceholder('Ask about this task…').fill('Remember for this robot: Keep the sensor cable clear.');
 await page.getByRole('button',{name:'Send message',exact:true}).click();
 await expect(page.locator('.assistant-message').last()).toContainText('device · tank');
 const notes=await (await request.get('/fixture/memories')).json();expect(notes[0].device_id).toBe('tank');
 expect(await page.evaluate(()=>localStorage.getItem('homebrain-session'))).toBe(saved.session_id);
 await choose(page,'SO101');await page.getByRole('button',{name:'Gripper camera',exact:true}).click();
 await expect(page.locator('.assistant-context')).toContainText('Viewing SO101 · wrist · Robots');
 expect((await (await request.get('/fixture/calls')).json()).filter((call:any)=>call.body)).toEqual([]);
});
