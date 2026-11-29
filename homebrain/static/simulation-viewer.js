/* Prefix adaptation only. Physics, rendering, models and camera controls remain upstream. */
(() => {
  // Studio4.0.1's own display cap; simulation and camera capture clocks are unchanged.
  try {if(localStorage.getItem('mjwv_fps_cap')===null)localStorage.setItem('mjwv_fps_cap','30');}
  catch {} // Restricted browser storage must not prevent the native viewer opening.
  const prefix = new URL('.', document.currentScript.src).pathname;
  const instance = crypto.randomUUID();
  const state = {instance, modelParsed:false, liveStateAfterParse:0, readySent:false};
  window.__homebrainNativeViewer = state;
  const rootPaths = /^\/(model|state|ui|drop)(\/|$)|^\/(assets|web_client)/;
  const rewrite = value => {
    const url = new URL(String(value), location.href);
    if (url.host === location.host && rootPaths.test(url.pathname)) url.pathname = prefix + url.pathname.slice(1);
    if (url.host === location.host && /\/(state|ui)$/.test(url.pathname)) url.searchParams.set('hb_view',instance);
    return url.href;
  };
  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input, init) => nativeFetch(input instanceof Request ? new Request(rewrite(input.url), input) : rewrite(input), init);
  const NativeSocket = window.WebSocket;
  window.WebSocket = class extends NativeSocket {
    constructor(url, protocols) {
      super(rewrite(url), protocols);
      if(new URL(String(url),location.href).pathname.endsWith('/state'))this.addEventListener('message',event=>{
        if(state.modelParsed&&typeof event.data!=='string'){
          state.liveStateAfterParse++;
          if(!state.readySent)afterFrames(4);
        }
      });
    }
  };
  function afterFrames(remaining){
    requestAnimationFrame(()=>remaining>1?afterFrames(remaining-1):notifyReady());
  }
  function notifyReady(){
    if(state.readySent)return;
    state.readySent=true;
    nativeFetch(prefix+'ready?instance='+encodeURIComponent(instance),{method:'POST',credentials:'same-origin'})
      .then(response=>{if(!response.ok)state.readySent=false;}).catch(()=>{state.readySent=false;});
  }
  homebrainSeedViewerModule(Module,state);
})();

function homebrainSeedViewerModule(module,state){
  const initialize = module.onRuntimeInitialized;
  module.onRuntimeInitialized = async function(...args){
    const parse = module.parseModelBuffer;
    module.parseModelBuffer = function(...values){const crc=parse(...values);if(crc)state.modelParsed=true;return crc;};
    return initialize.apply(this,args);
  };
}
