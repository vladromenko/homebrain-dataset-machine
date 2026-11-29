let enabled = false;
let active: AudioBufferSourceNode | null = null;
let context: AudioContext | null = null;
let pending:AbortController|null=null;
let generation=0;
export function enableSpeech() {
  enabled = true; context ||= new AudioContext();
  return context.resume();
}
export async function speak(text: string) {
  if (!enabled || !context || context.state !== 'running') return;
  stopSpeech();const current=generation;
  const voice=window.speechSynthesis?.getVoices().find(voice=>voice.localService&&voice.lang.toLowerCase().startsWith('en'));
  if(voice){const utterance=new SpeechSynthesisUtterance(text.slice(0,1800));utterance.voice=voice;window.speechSynthesis.speak(utterance);return;}
  pending=new AbortController();
  const response = await fetch('/api/speak', { method:'POST',signal:pending.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({text:text.slice(0,1800)}) });
  if (!response.ok) throw new Error('Local English speech is unavailable');
  const buffer = await context.decodeAudioData(await response.arrayBuffer());
  if(!enabled||generation!==current)return;
  const source = context.createBufferSource(); source.buffer=buffer; source.connect(context.destination); source.start(); active = source;
}

export function stopSpeech() {
  generation+=1;pending?.abort();pending=null;
  window.speechSynthesis?.cancel();
  try { active?.stop(); } catch {}
  active = null;
}

export function muteSpeech() {
  enabled = false; stopSpeech();
  window.dispatchEvent(new Event('homebrain-mute-speech'));
}
