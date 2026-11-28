import { robotKey, tankKeys, typing } from './controlMappings';

export function installScreenInput(ws: WebSocket, state: any, send: (packet: any) => void, robot: string) {
  const handler = (event: Event) => {
    const {code, pressed} = (event as CustomEvent).detail;
    if (!robotKey(code, robot)) return;
    if (pressed && (document.hidden || !document.hasFocus() || typing() || document.querySelector('[role=dialog]'))) return;
    if (pressed) state.screen.add(code); else state.screen.delete(code);
    if (robot === 'tank') send({kind: 'key', key: tankKeys[code], pressed, source: `screen:${code}`});
  };
  ws.addEventListener('homebrain-screen-key', handler);
  return () => ws.removeEventListener('homebrain-screen-key', handler);
}
