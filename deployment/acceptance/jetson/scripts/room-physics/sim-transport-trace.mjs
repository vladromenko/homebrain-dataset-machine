export function probeFailure(error){
 return String(error).split('\n')[0];
}

async function probe(context,port,path){
 const started_ms=Date.now();
 try{const response=await context.request.get(`http://127.0.0.1:${port}${path}`,{timeout:5000});return {port,started_ms,finished_ms:Date.now(),duration_ms:Date.now()-started_ms,status:response.status()};}
 catch(error){return {port,started_ms,finished_ms:Date.now(),duration_ms:Date.now()-started_ms,error:probeFailure(error)};}
}

export async function traceSimulation(page,context,report,kind){
 report.transport=[];const pending=new WeakMap();let probing=false;
 await page.addInitScript(()=>{
  if(window!==window.top)return;const rows=[];window.__homebrainFocusTrace=rows;
  const sample=event=>{rows.push({wall_ms:Date.now(),event,focused:document.hasFocus(),hidden:document.hidden,active:document.activeElement?.tagName,dialog:!!document.querySelector('[role=dialog]'),pointer_lock:!!document.pointerLockElement});if(rows.length>1000)rows.shift();};
  for(const event of ['focus','blur','visibilitychange','focusin'])window.addEventListener(event,()=>sample(event),true);
  setInterval(()=>sample('sample'),500);
 });
 page.on('request',request=>{const path=new URL(request.url()).pathname;if(!path.includes('/simulation/')&&path!=='/api/lab/v1/observation-capture')return;const row={path,method:request.method(),command:request.postDataJSON()?.command,started_ms:Date.now()};report.transport.push(row);pending.set(request,row);});
 page.on('response',response=>{const row=pending.get(response.request());if(row)Object.assign(row,{status:response.status(),finished_ms:Date.now(),duration_ms:Date.now()-row.started_ms,timing:response.request().timing()});});
 page.on('requestfailed',request=>{const row=pending.get(request);if(row)Object.assign(row,{failed:request.failure(),finished_ms:Date.now(),duration_ms:Date.now()-row.started_ms});});
 const ports=kind==='shared'?8038:8032;report.probes=[];
 const timer=setInterval(async()=>{
  if(probing)return;probing=true;
  try{const results=await Promise.all([[8090,'/api/health'],[8030,'/api/health'],[ports,'/observations/state']].map(([port,path])=>probe(context,port,path)));report.probes.push({wall_ms:Date.now(),results});}
  finally{probing=false;}
 },750);
 return async()=>{clearInterval(timer);report.browser_focus=await page.evaluate(()=>window.__homebrainFocusTrace).catch(()=>[]);};
}
