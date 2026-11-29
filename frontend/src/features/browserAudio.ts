export async function browserCapture(onText:(text:string)=>void,setListening:(value:boolean)=>void,setError:(value:string)=>void,signal:AbortSignal) {
 if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw new Error('This browser needs trusted HTTPS and microphone recording support.');
 const stream=await navigator.mediaDevices.getUserMedia({audio:true});
 if(signal.aborted){stream.getTracks().forEach(track=>track.stop());signal.throwIfAborted();}
 const mime=['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm'].find(type=>MediaRecorder.isTypeSupported(type));
 let media:MediaRecorder;
 try{media=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);}catch(error){stream.getTracks().forEach(track=>track.stop());throw error;}
 const chunks:BlobPart[]=[];let failed=false;
 const cancel=()=>{if(media.state==='recording')media.stop();};
 const timeout=setTimeout(cancel,15000);signal.addEventListener('abort',cancel,{once:true});
 media.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
 media.onerror=()=>{failed=true;setError('Browser microphone recording failed. Check its device permission.');cancel();};
 stream.getTracks().forEach(track=>{track.onended=()=>{failed=true;setError('Microphone disconnected or permission changed. Select it again before speaking.');cancel();};});
 media.onstop=async()=>{
  clearTimeout(timeout);signal.removeEventListener('abort',cancel);stream.getTracks().forEach(track=>track.stop());setListening(false);
  if(signal.aborted||failed)return;
  try{
   const response=await fetch('/api/transcribe',{method:'POST',credentials:'same-origin',signal,body:new Blob(chunks,{type:media.mimeType})});
   const result=await response.json();
   if(!response.ok)throw new Error(result.detail||'Local English speech recognition is unavailable');
   if(result.text&&!signal.aborted)onText(result.text);
  }catch(error){if(!signal.aborted)setError(String(error));}
 };
 media.start();return media;
}
