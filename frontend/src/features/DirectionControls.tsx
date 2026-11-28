import { useEffect, useRef, useState } from 'react';
import { ArrowUp, ArrowDown, ArrowLeft, ArrowRight, RotateCcw, RotateCw } from 'lucide-react';
import { Button } from '@/components/ui/button';

export function DirectionControls({robot, control, enabled}: any) {
  if (robot === 'so101') return <div className="leader-instruction"><strong>Use the physical leader arm</strong>
    <p>Its movement controls the SO101 follower. Keep the workspace camera in view.</p></div>;
  return <><div className="direction-pad" aria-label="Robot base directions">
    <HoldButton code="KeyW" label="Forward" enabled={enabled} control={control}><ArrowUp/></HoldButton>
    <HoldButton code="KeyA" label={robot === 'tank' ? 'Turn left' : 'Left'} enabled={enabled} control={control}><ArrowLeft/></HoldButton>
    <HoldButton code="KeyS" label="Back" enabled={enabled} control={control}><ArrowDown/></HoldButton>
    <HoldButton code="KeyD" label={robot === 'tank' ? 'Turn right' : 'Right'} enabled={enabled} control={control}><ArrowRight/></HoldButton>
  </div>{robot === 'rosmaster' && <div className="rotation-buttons">
    <HoldButton code="KeyQ" label="Rotate left" enabled={enabled} control={control}><RotateCcw/></HoldButton>
    <HoldButton code="KeyE" label="Rotate right" enabled={enabled} control={control}><RotateCw/></HoldButton>
  </div>}</>;
}

function HoldButton({code, label, enabled, control, children}: any) {
  const down = useRef(false);
  const [pressed, setPressed] = useState(false);
  const release = () => {if (down.current) control.screenKey(code, false); down.current = false; setPressed(false);};
  useEffect(() => {if (!enabled) release(); return release;}, [enabled]);
  function press(event: React.PointerEvent<HTMLButtonElement>) {
    if (!enabled || event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId); down.current = true; setPressed(true); control.screenKey(code, true);
  }
  return <Button variant={pressed ? 'default' : 'outline'} className="hold-direction" aria-label={`Hold to move ${label.toLowerCase()}`}
    disabled={!enabled} onPointerDown={press} onPointerUp={release} onPointerCancel={release} onLostPointerCapture={release}>
    {children}<span>{label}</span></Button>;
}
