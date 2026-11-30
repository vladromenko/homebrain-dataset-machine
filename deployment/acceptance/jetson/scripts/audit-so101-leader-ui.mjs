import fs from 'node:fs';
import {chromium} from '/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine/frontend/node_modules/playwright/index.mjs';
const stage=JSON.parse(fs.readFileSync('work/deployment-stage.json'));
const cfg=JSON.parse(fs.readFileSync(stage.release+'/config.local.json'));
const out='outputs/verification/leader-passive-'+new Date().toISOString().replaceAll(':','-');fs.mkdirSync(out,{recursive:true});
const report={scope:'Actual deployed passive UI inspection; no Start/control/recording/calibration commands',source:stage.revision,requests:[],blocked:[],errors:[]};
const previewOnly=process.env.HOMEBRAIN_TEST_CAMERA_CONNECT==='1';if(previewOnly)report.scope='Actual ordinary SO101 workspace and existing native camera-only connection; no motor/control/writer start';
const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
try {
 const context=await browser.newContext({viewport:{width:1440,height:1000}});
 await context.request.post('http://127.0.0.1:8090/api/login',{data:{token:fs.readFileSync(cfg.runtime+'/access-token','utf8').trim()}});
 const before=await(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();if(before.teleoperation.active||before.recording.active||before.teleoperation.hardware_open)throw Error('Preserve an existing native hardware owner');report.native_before={generation:before.hardware_stop_generation,preview:before.preview};
 const page=await context.newPage();
 await page.route('**/*',async route=>{const q=route.request();const pathname=new URL(q.url()).pathname;
  if(q.method()!=='GET'&&!['/api/lab/v1/manual/select','/api/lab/v1/select','/api/lab/v1/view-context',...(previewOnly?['/api/lab/v1/so101/preview']:[])].includes(pathname)){report.blocked.push({method:q.method(),path:pathname});await route.abort('blockedbyclient');return;}
  report.requests.push({method:q.method(),path:pathname});await route.continue();
 });
 page.on('pageerror',e=>report.errors.push(String(e)));
 await page.goto('http://127.0.0.1:8090/lab');
 await page.locator('.robot-entry').filter({has:page.getByRole('heading',{name:'SO101',exact:true})}).getByRole('button',{name:'Control',exact:true}).click();
 const input=page.getByLabel('SO101 input mode',{exact:true});await input.selectOption('leader');
 await page.getByRole('button',{name:'Start control',exact:true}).waitFor();
 if(previewOnly){const [response]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/lab/v1/so101/preview')&&r.request().method()==='POST'),page.getByRole('button',{name:'Connect SO101 cameras',exact:true}).click()]);report.preview_response=await response.json();if(!response.ok()||!report.preview_response.camera_only||report.preview_response.torque_enabled)throw Error('Native camera-only connection was not acknowledged');await page.getByText('Cameras connected. Live views show current frame freshness.',{exact:true}).waitFor();report.live_images=[];for(const role of ['top','wrist']){await page.getByRole('button',{name:role==='top'?'Workspace camera':'Gripper camera',exact:true}).click();const img=page.getByAltText('so101 '+role,{exact:true});await img.evaluate(img=>new Promise((resolve,reject)=>{if(img.complete&&img.naturalWidth)return resolve(true);img.onload=()=>resolve(true);img.onerror=()=>reject(Error('Native camera image failed'));}));report.live_images.push(await img.evaluate(img=>({role:img.alt,width:img.naturalWidth,height:img.naturalHeight})));}await page.getByRole('button',{name:'Workspace camera',exact:true}).click();}
 report.common={body:await page.locator('main').innerText(),input_options:await input.locator('option').allTextContents(),start_enabled:await page.getByRole('button',{name:'Start control',exact:true}).isEnabled(),stop_visible:await page.getByRole('button',{name:'STOP SO101',exact:true}).isVisible(),build:await(await context.request.get('http://127.0.0.1:8090/api/health')).json()};
 await page.screenshot({path:out+'/common-leader.png',fullPage:true});
 const native=await context.newPage();await native.route('**/*',async route=>{if(route.request().method()!=='GET'){report.blocked.push({native:true,method:route.request().method(),path:new URL(route.request().url()).pathname});await route.abort('blockedbyclient');}else await route.continue();});
 await native.goto('http://127.0.0.1:8020');await native.waitForTimeout(1000);
 report.native={title:await native.title(),buttons:await native.getByRole('button').allTextContents(),body:(await native.locator('body').innerText()).slice(0,14000)};
 await native.screenshot({path:out+'/native-recovery.png',fullPage:true});
 const status=await(await context.request.get('http://127.0.0.1:8020/api/lab/status')).json();report.native_idle={controller:status.teleoperation.active,recording:status.recording.active,hardware:status.teleoperation.hardware_open};
 if(status.hardware_stop_generation!==before.hardware_stop_generation||status.teleoperation.active||status.recording.active||status.teleoperation.hardware_open)throw Error('Native hardware ownership changed');report.native_after={generation:status.hardware_stop_generation,preview:status.preview};
 report.status=previewOnly?'PASS_ACTUAL_ORDINARY_STUDIO_CAMERA_CONNECT_NO_CONTROL_OR_RECORDING':'PASSIVE_UI_CAPTURED_NO_PHYSICAL_QUALIFICATION';
}catch(e){report.error=String(e);process.exitCode=1;}
finally{fs.writeFileSync(out+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,error:report.error,blocked:report.blocked,common:report.common&&{start_enabled:report.common.start_enabled,input_options:report.common.input_options},report:out+'/report.json'}));await browser.close();}
