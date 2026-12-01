import {useEffect,useState} from 'react';

export const controlWindowFocused=()=>!document.hidden&&document.hasFocus();

export function useControlFocus() {
 const [focused,setFocused]=useState(controlWindowFocused);
 useEffect(()=>{
  const update=()=>setFocused(controlWindowFocused());
  const blur=()=>setFocused(false);
  window.addEventListener('focus',update);window.addEventListener('blur',blur);
  document.addEventListener('visibilitychange',update);update();
  return()=>{window.removeEventListener('focus',update);window.removeEventListener('blur',blur);
   document.removeEventListener('visibilitychange',update);};
 },[]);
 return focused;
}
