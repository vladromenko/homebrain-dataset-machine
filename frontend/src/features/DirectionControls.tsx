import { ArrowUp, ArrowDown, ArrowLeft, ArrowRight, RotateCcw, RotateCw } from 'lucide-react';
import {HoldButton} from './HoldButton';

export function DirectionControls({robot, control, enabled}: any) {
  if (robot === 'so101') return null;
  enabled=enabled&&(robot!=='rosmaster'||control.rosmaster?.base===true);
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
