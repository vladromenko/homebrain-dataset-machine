import {useEffect,useRef,useState} from 'react';
import {Button} from '@/components/ui/button';

export function HoldButton({code,label,enabled,control,children,onHold}:any) {
 const pointers=useRef(new Set<number>());
 const [pressed,setPressed]=useState(false);
 const apply=(value:boolean)=>onHold?onHold(value):control.screenKey(code,value);
 const release=()=>{if(pointers.current.size)apply(false);pointers.current.clear();setPressed(false);};
 useEffect(()=>{if(!enabled)release();return release;},[enabled]);
 useEffect(()=>{
  const hidden=()=>{if(document.hidden)release();};
  window.addEventListener('blur',release);window.addEventListener('homebrain-clear-control-inputs',release);
  document.addEventListener('visibilitychange',hidden);
  return()=>{release();window.removeEventListener('blur',release);window.removeEventListener('homebrain-clear-control-inputs',release);document.removeEventListener('visibilitychange',hidden);};
 },[]);
 function press(event:React.PointerEvent<HTMLButtonElement>) {
  if(!enabled||event.button!==0)return;
  event.preventDefault();event.currentTarget.setPointerCapture(event.pointerId);
  pointers.current.add(event.pointerId);setPressed(true);apply(true);
 }
 function lift(event:React.PointerEvent<HTMLButtonElement>) {
  pointers.current.delete(event.pointerId);
  if(!pointers.current.size){apply(false);setPressed(false);}
 }
 return <Button variant={pressed?'default':'outline'} className="hold-direction" aria-label={`Hold to move ${label.toLowerCase()}`}
  aria-pressed={pressed} disabled={!enabled} onPointerDown={press} onPointerUp={lift} onPointerCancel={lift} onLostPointerCapture={lift}
  onContextMenu={event=>event.preventDefault()}>{children}<span>{label}</span></Button>;
}
