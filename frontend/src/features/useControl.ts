import { useEffect, useRef, useState } from 'react';
import { lab, type Session } from '@/lib/api';
import { tankKeys, robotKey, typing, standardPad, neutralPad, rosInput } from './controlMappings';
import { installScreenInput } from './screenInput';
import {installSo101Input} from './so101Input';
import {rosmasterAccess,resetRosmasterProfile,type RosmasterAccess} from './rosmasterProfile';
import {useControlFocus,controlWindowFocused} from './useControlFocus';
import {releaseControlEditor} from './controlEditor';
type Send = (value: unknown) => void;
type InputState = { keys: Set<string>; screen: Set<string>; locked: Set<string>; padBlocked: boolean; buttons: Set<number>;profile?:string };
const modal = () => !!document.querySelector('[role="dialog"]');

export function useControl(session: Session | null) {
  const focused=useControlFocus();
  const socket = useRef<WebSocket | null>(null); const precision = useRef(true);
  const proof = useRef({time: 0, epoch: '',window:''});
  const snapshot=useRef(session);snapshot.current=session;
  const manual=useRef<any>(null);
  const observed=useRef<any>({});
  const paused=useRef(false);const [released,setReleased]=useState(false);
  const [epoch, setEpoch] = useState(0);
  const [native, setNative] = useState<any>({}); const [connected, setConnected] = useState(false);
  useEffect(()=>{paused.current=false;setReleased(false);},[session?.session_id]);
  useEffect(() => {
    if (!session || session.domain !== 'physical' || paused.current || !focused || !controlWindowFocused()) return;
    proof.current = {time: 0, epoch: '',window:''};setReleased(false);
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${lab}/control/${session.session_id}`);
    let retry: ReturnType<typeof setTimeout>;
    socket.current = ws; ws.onopen = () => {if(!controlWindowFocused()){ws.close();return;}setConnected(true);};
    ws.onclose = () => { proof.current.time = 0; setConnected(false);if(!paused.current&&controlWindowFocused())retry = setTimeout(() => {if(controlWindowFocused())setEpoch(value => value + 1);}, 2000); };
    ws.onmessage = event => { const message = JSON.parse(event.data); if (message.data) {observed.current=message.data;setNative(message.data);manual.current=message.data.manual;ws.dispatchEvent(new Event('homebrain-rosmaster-profile'));}
      if(message.kind==='manual_rearm_required'&&message.input_epoch===proof.current.epoch)window.dispatchEvent(new Event('homebrain-clear-control-inputs'));
      if(message.kind==='motion_policy_changed'){proof.current.time=0;window.dispatchEvent(new Event('homebrain-clear-control-inputs'));window.dispatchEvent(new Event('homebrain-motion-policy-changed'));}
      if(message.kind==='control_released'){paused.current=true;setReleased(true);proof.current.time=0;}
      if (message.kind === 'browser_lease') proof.current = {time: message.focused ? Date.now() : 0, epoch: message.input_epoch,window:message.input_window||''}; };
    const cleanupManual=session.robot_id==='so101'?installSo101Input(ws,precision,()=>({session:snapshot.current,manual:manual.current||snapshot.current?.readiness.manual,proof:proof.current})):()=>{};
    const cleanup = installInputs(ws, session.robot_id, precision,()=>rosmasterAccess(snapshot.current,observed.current));
    return () => { ws.onclose = null; clearTimeout(retry);cleanupManual(); cleanup(); ws.close(); socket.current = null; manual.current=null;observed.current={};setConnected(false); setNative({}); };
  }, [session?.session_id, epoch,focused]);
  function send(packet: unknown) { if((packet as any)?.kind==='native_action')releaseControlEditor();if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(packet)); }
  return { native,rosmaster:rosmasterAccess(session,native), connected, send,released,reconnect:()=>{paused.current=false;setEpoch(value=>value+1);},handoff:()=>{socket.current?.dispatchEvent(new Event('homebrain-clear-inputs'));send({kind:'handoff'});}, clear: () => socket.current?.dispatchEvent(new Event('homebrain-release')), clearInputs: () => socket.current?.dispatchEvent(new Event('homebrain-clear-inputs')),
    ready: () => controlWindowFocused() && observed.current.read_only!==true && socket.current?.readyState === WebSocket.OPEN && Date.now() - proof.current.time < 500 ? proof.current.epoch : null,
    screenKey: (code: string, pressed: boolean) => {if(pressed)releaseControlEditor();socket.current?.dispatchEvent(new CustomEvent('homebrain-screen-key', {detail: {code, pressed}}));},
    manualKey:(joint:string,direction:number,pressed:boolean)=>{if(pressed)releaseControlEditor();socket.current?.dispatchEvent(new CustomEvent('homebrain-manual-input',{detail:{joint,direction,pressed,source:`screen:${joint}:${direction}`}}));},
    setPrecision: (value: boolean) => { precision.current = value; } };
}

function keyHandler(state: InputState, send: Send, robot: string) {
  return (event: KeyboardEvent, pressed: boolean) => {
    if (!pressed) { state.keys.delete(event.code); state.locked.delete(event.code); }
    if (pressed && (event.code === 'Escape' || (event.code === 'Space' && !typing()))) {
      event.preventDefault(); state.keys.clear(); state.padBlocked = true; send({ kind:'clear' }); return;
    }
    if(pressed&&event.repeat&&!state.keys.has(event.code))return;
    if (pressed && (typing() || modal())) { state.locked.add(event.code); return; }
    if (state.locked.has(event.code)) return;
    if (pressed) state.keys.add(event.code);
    if (!robotKey(event.code, robot)) return;
    event.preventDefault();
    if (robot === 'tank') send({ kind:'key',key:tankKeys[event.code],source:'keyboard:'+event.code,pressed });
  };
}

function focusedInput(state: InputState, send: Send, robot: string, precision: React.RefObject<boolean>,access:RosmasterAccess) {
  if (document.hidden || !document.hasFocus()) return;
  send({ kind:'heartbeat' });
  const blocked = typing() || modal(); const pad = standardPad();
  if (pad && neutralPad(pad) && !blocked) state.padBlocked = false;
  if (robot === 'rosmaster') send(rosInput(blocked ? new Set() : new Set([...state.keys, ...state.screen]), state.padBlocked || blocked ? null : pad, precision.current,access));
  if (robot === 'rosmaster' && access.arm && pad && !state.padBlocked && !blocked) presetButtons(state, pad, send);
  if (robot === 'tank' && pad && !state.padBlocked && !blocked) tankPad(pad, send);
  if (pad?.buttons[1]?.pressed && !state.padBlocked && !blocked) { state.keys.clear(); state.padBlocked = true; send({ kind:'clear' }); }
}

function installInputs(ws: WebSocket, robot: string, precision: React.RefObject<boolean>,access:()=>RosmasterAccess) {
  const state: InputState = { keys:new Set(),screen:new Set(),locked:new Set(),padBlocked:true,buttons:new Set() };
  const send: Send = value => { if (ws.bufferedAmount > 65536) ws.close();
    else if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(value)); };
  const clear = (release = false) => { state.keys.forEach(key => state.locked.add(key)); state.keys.clear(); state.screen.clear(); state.padBlocked = true; send({ kind:release ? 'clear' : 'clear_inputs' }); };
  const removeScreen = installScreenInput(ws, state, send, robot);
  const handler = keyHandler(state, send, robot);
  const down = (event: KeyboardEvent) => handler(event,true); const up = (event: KeyboardEvent) => handler(event,false);
  const focus = () => { if (typing() || modal()) clear(); };
  const zero = () => clear();
  const profile=()=>{if(robot==='rosmaster')resetRosmasterProfile(state,access(),()=>window.dispatchEvent(new Event('homebrain-clear-control-inputs')));};
  ws.addEventListener('homebrain-rosmaster-profile',profile);
  ws.addEventListener('homebrain-clear-inputs', zero);
  window.addEventListener('homebrain-clear-control-inputs', zero);
  const loss = () => clear(true);
  ws.addEventListener('homebrain-release', loss); const visibility = () => { if (document.hidden) loss(); };
  const timer = setInterval(() => {profile();focusedInput(state,send,robot,precision,access());},100);
  const observer = new MutationObserver(() => { if (modal()) clear(); });
  observer.observe(document.body,{ childList:true,subtree:true });
  window.addEventListener('keydown',down); window.addEventListener('keyup',up); window.addEventListener('blur',loss);
  window.addEventListener('gamepaddisconnected',loss); document.addEventListener('visibilitychange',visibility); document.addEventListener('focusin',focus);
  return () => { removeScreen();ws.removeEventListener('homebrain-rosmaster-profile',profile); window.removeEventListener('homebrain-clear-control-inputs',zero); ws.removeEventListener('homebrain-clear-inputs', zero); ws.removeEventListener('homebrain-release', loss); clearInterval(timer); observer.disconnect(); loss(); window.removeEventListener('keydown',down); window.removeEventListener('keyup',up); window.removeEventListener('blur',loss); window.removeEventListener('gamepaddisconnected',loss); document.removeEventListener('visibilitychange',visibility); document.removeEventListener('focusin',focus); };
}

function tankPad(pad: Gamepad, send: Send) {
  const [x,y] = pad.axes;
  for (const [key,pressed] of Object.entries({ up:y < -.2,down:y > .2,left:x < -.2,right:x > .2 })) send({ kind:'key',key,source:'gamepad:'+key,pressed });
}

function presetButtons(state: InputState, pad: Gamepad, send: Send) {
  for (const [button, name] of [[0, 'look'], [2, 'carry']] as const) {
    const pressed = pad.buttons[button]?.pressed;
    if (pressed && !state.buttons.has(button)) send({kind: 'native_action', action: 'preset', name});
    if (pressed) state.buttons.add(button); else state.buttons.delete(button);
  }
}
