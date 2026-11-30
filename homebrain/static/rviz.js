import RFB from './core/rfb.js';

async function connect() {
  const status=document.querySelector('#status');
  try {
    const response=await fetch('/api/lab/v1/rviz',{credentials:'same-origin'});
    if(!response.ok)throw new Error('Session expired; reopen Homebrain.');
    const state=await response.json();
    if(state.state!=='running')throw new Error(state.message||'Open RViz from the sensor workspace.');
    const url=new URL('websockify',location.href);url.protocol=location.protocol==='https:'?'wss:':'ws:';
    url.searchParams.set('session',state.session_id);
    const rfb=new RFB(document.querySelector('#screen'),url.href,{shared:true});
    rfb.scaleViewport=true;rfb.resizeSession=false;
    rfb.addEventListener('connect',()=>{status.textContent=`${state.domain} · ${state.robot_id.toUpperCase()} · native RViz · camera navigation only`;});
    rfb.addEventListener('disconnect',()=>{status.textContent='RViz disconnected. Reopen explicitly; robot controls remain in Homebrain.';});
    window.addEventListener('pagehide',()=>rfb.disconnect(),{once:true});
  } catch(error) {status.textContent=String(error);}
}
connect();
