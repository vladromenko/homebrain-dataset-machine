export function CaptureQuality({quality,phase}:any) {
  const status=phase==='complete'?quality?.status||'not_checked':phase==='recording'?'awaiting_native_save':'incomplete';
  const labels:Record<string,string>={accepted_technical:'Accepted technical',needs_review:'Needs review',not_checked:'Not checked',awaiting_native_save:'Awaiting native save',incomplete:'Incomplete'};
  return <div className="capture-quality"><p role="status">Technical quality: {labels[status]||status.replaceAll('_',' ')}</p>
    {quality?.issues?.length>0&&<details><summary>{issue(quality.issues[0])}</summary><ul>
      {quality.issues.map((row:any,index:number)=><li key={index}>{issue(row)}</li>)}
    </ul><p>Saved observation continuity only. Source/transport/load cause is unproven; this is not a hardware fault diagnosis.</p></details>}
    {status==='not_checked'&&<p className="muted">{quality?.reason||'No saved continuity review. Native save/readback is a separate check.'}</p>}
  </div>;
}

function issue(row:any) {
  const source=(row.topic||'capture').replace('/explorer3/robots/','').replaceAll('/',' · ');
  const labels:Record<string,string>={timestamp_regression:'saved timestamps go backwards',duplicate_source_timestamp:'repeated source timestamp',source_clock_unavailable:'source clock unavailable',
    source_frame_changed:'source frame changed during capture',insufficient_temporal_samples:'too few source samples',
    constant_image_payload_needs_review:'identical saved image payloads; review the source',no_image_or_scan_observations:'no saved images or scans'};
  return `${source}: ${row.code==='message_gap'?`message gap ${row.max_gap_s} s`:labels[row.code]||row.code.replaceAll('_',' ')}`;
}
