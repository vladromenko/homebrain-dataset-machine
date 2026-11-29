import {useEffect,useRef,useState} from 'react';
import {Mic} from 'lucide-react';
import {Button} from '@/components/ui/button';
import {api,lab} from '@/lib/api';
import {stopSpeech} from '@/lib/speech';
import {operatorIntent} from './operatorIntent';
import {browserCapture} from './browserAudio';

export function VoiceInput({onText,context}:{context:any;onText:(text:string,fence:any)=>void}) {
 const voice=useVoiceInput(onText,context);
 return <span className="voice-input"><select aria-label="Push-to-talk microphone" value={voice.source} disabled={voice.listening}
  onChange={event=>voice.setSource(event.target.value)}><option value="homebrain">Homebrain mic</option><option value="browser">This device mic</option></select>
  <Button variant={voice.listening?'destructive':'ghost'} size="icon" onClick={voice.toggle}
   aria-label={voice.listening?'Stop listening':'Push to talk'}><Mic size={16}/></Button>
  {voice.error&&<span role="alert">{voice.error}</span>}</span>;
}

function useVoiceInput(onText:(text:string,fence:any)=>void,context:any) {
 const [listening,setListening]=useState(false),[source,setSource]=useState('homebrain'),[error,setError]=useState('');
 const recorder=useRef<MediaRecorder|null>(null),pending=useRef<AbortController|null>(null);
 useEffect(()=>{
  const cancel=()=>{pending.current?.abort();recorder.current?.state==='recording'&&recorder.current.stop();setListening(false);};
  const hidden=()=>{if(document.hidden)cancel();};
  document.addEventListener('visibilitychange',hidden);window.addEventListener('offline',cancel);
  return()=>{cancel();document.removeEventListener('visibilitychange',hidden);window.removeEventListener('offline',cancel);};
 },[]);
 async function toggle() {
  if(recorder.current?.state==='recording'){recorder.current.stop();return;}
  if(listening){pending.current?.abort();setListening(false);return;}
  pending.current?.abort();const request=new AbortController();pending.current=request;setError('');setListening(true);stopSpeech();
  try {
   await api(`${lab}/voice`,{enabled:false},request.signal);
   const fence=await operatorIntent(context.current);
   const transcript=(text:string)=>{if(!request.signal.aborted)onText(text,fence);};
   if(source==='homebrain'){
    const result=await api('/api/microphone/capture',{},request.signal);
    if(result.text)transcript(result.text);else setError('No English speech detected. Authorize the Homebrain microphone in Settings.');
    setListening(false);
   }else recorder.current=await browserCapture(transcript,setListening,setError,request.signal);
  }catch(failure){if(!request.signal.aborted)setError(String(failure));setListening(false);}
 }
 return {listening,source,setSource,error,toggle};
}
