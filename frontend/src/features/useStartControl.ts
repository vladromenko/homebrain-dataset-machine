import { useEffect, useRef, useState } from 'react';
import { startControl, recordFromControl } from './startControl';

export function useStartControl(robot: string, session: any, retain: any, control: any,inputMode?:string,datasetChoice?:any) {
  const request = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState('');
  const [error, setError] = useState('');
  const stop = () => {request.current?.abort(); control.clear();};
  useEffect(() => {
    const cancel = () => {if (request.current) stop();};
    const hidden = () => {if (document.hidden) cancel();};
    const input = () => {if (document.activeElement?.matches('input,textarea,[contenteditable=true]') || document.querySelector('[role=dialog]')) cancel();};
    window.addEventListener('blur', cancel); document.addEventListener('visibilitychange', hidden); document.addEventListener('focusin', input);
    return () => {cancel(); window.removeEventListener('blur', cancel); document.removeEventListener('visibilitychange', hidden); document.removeEventListener('focusin', input);};
  }, [robot]);
  async function begin() {
    if (request.current) return;
    const pending = new AbortController(); request.current = pending;
    setBusy(true); setError(''); setPhase('Checking devices…'); control.clearInputs();
    try {await startControl(robot, session, {retain, phase: setPhase, ready: control.ready,inputMode}, pending.signal);}
    catch (failure) {setError(pending.signal.aborted ? 'Control cancelled. Press Start control when this view is focused.' : String(failure));}
    finally {request.current = null; setBusy(false);}
  }
  async function record() {
    if (request.current || !session) return;
    if(robot==='so101')window.dispatchEvent(new Event('homebrain-clear-control-inputs'));
    const pending = new AbortController(); request.current = pending;
    setBusy(true); setError(''); setPhase('Starting recording…');
    try {await recordFromControl(session,{retain,ready:control.ready,datasetChoice:robot==='so101'?datasetChoice:undefined},pending.signal);}
    catch (failure) {setError(String(failure));}
    finally {request.current = null;setBusy(false);}
  }
  return {busy, phase, error, begin, stop, record};
}
