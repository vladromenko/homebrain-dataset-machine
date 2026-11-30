import assert from 'node:assert/strict';
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';

export function classifyReleasedInputs(report) {
  const results=[];
  for(const error of report.native_http_errors){
    assert.equal(error.status,409,JSON.stringify(error));assert.equal(error.command,'input',JSON.stringify(error));
    assert(error.body.includes('Obsolete input ownership'),JSON.stringify(error));const args=error.arguments;
    if(report.expiry_check&&report.delayed_input?.arguments.sequence===args.sequence&&report.delayed_input?.arguments.input_epoch===args.input_epoch){
      assert(report.expiry_check.owner_and_recording_retained&&report.expiry_check.obsolete_key_did_not_resume);
      results.push({kind:'deliberate_input_expiry_rejected',sequence:args.sequence,input_epoch:args.input_epoch,source:error});
    }else{
      const sent=report.requests.find(row=>row.command==='input'&&row.arguments.operator===args.operator&&row.arguments.sequence===args.sequence&&row.arguments.input_epoch===args.input_epoch);
      assert(sent,'Rejected packet must match the exact logged browser request');
      const release=report.requests.find(row=>row.command==='neutral'&&row.arguments.operator===args.operator&&row.wall_time_ms>sent.wall_time_ms&&row.wall_time_ms<error.wall_time_ms);
      assert(release,'Only an older input rejected after a later release is expected here');
      const measured=report.measurements.find(row=>row.during?.input_epoch===args.input_epoch&&row.during?.held_input&&row.after?.input_epoch!==args.input_epoch&&row.after?.recording&&row.after?.owner===args.operator&&!row.after?.held_input);
      assert(measured,'Native measured movement, changed hold epoch, same writer and released input must be recorded');
      assert(measured.held_simulation_s>=.25);assert(measured.during.input_receipt.sequence<args.sequence);
      assert(measured.after.input_receipt.accepted_monotonic_ns>args.snapshot_monotonic_ns);
      results.push({kind:'obsolete_input_rejected_after_release',sequence:args.sequence,input_epoch:args.input_epoch,
        request_wall_ms:sent.wall_time_ms,release_wall_ms:release.wall_time_ms,rejection_wall_ms:error.wall_time_ms,
        movement:{robot:measured.robot,direction:measured.direction,delta:measured.delta,held_simulation_s:measured.held_simulation_s,accepted_sequence:measured.during.input_receipt.sequence},
        after:{owner:measured.after.owner,recording:measured.after.recording,held_input:measured.after.held_input,input_epoch:measured.after.input_epoch,receipt:measured.after.input_receipt},source:error});
    }
  }
  return results;
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const source=process.argv[2],out=process.argv[3],report=JSON.parse(fs.readFileSync(source));
 const result={status:'PASS_PRECISE_NATIVE_RELEASE_REJECTIONS_WITH_OWNER_WRITER_AND_MEASURED_MOVEMENT_EVIDENCE',source_report:source,expected_rejections:classifyReleasedInputs(report),not_a_movement_claim_for_rejected_packet:true};
 fs.writeFileSync(out,JSON.stringify(result,null,2));console.log(JSON.stringify({status:result.status,count:result.expected_rejections.length,out}));
}
