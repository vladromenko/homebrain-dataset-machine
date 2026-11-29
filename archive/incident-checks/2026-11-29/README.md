# Incident check source archive

These are inert text snapshots of engineering check scripts, preserved for review and reproduction analysis. They are outside the application and are not an executable acceptance suite. Private configuration, tokens, raw datasets and runtime logs are excluded.

- `check-elbow-followup.mjs.txt`: actual deployed UI point checks with on-demand native Goal_Position/Present_Position/current/load readback. Compare readback-only adapter08bfd78 and hold adapter3eaf106.
- `check-smart-technical-recording.mjs.txt`: retained Smart Swarm scenario. It has not completed a real project recording. Its pre-record >0.1-degree threshold rejected a measured one-tick +0.087912-degree response. This is a known test acceptance limitation, not evidence of a broken actuator. Native recording/reload checks later in this script are therefore not reported as passed.
- `live-stop-recovery.mjs.txt`: retired renderer-freeze experiment. The attempted freeze did not suppress held-key traffic, and the displacement guard ran too late; observed movement exceeded the point-check bound. The script contains an unconditional retirement guard. Do not execute its body.
- `live-input-expiry.mjs.txt`: subsequent bounded one-packet loss/page-close/reload check, using actual deployed/native responses. Its earlier result does not automatically qualify later controller revisions.

Actual hardware motion requires the user to be present and explicit bounded authorization. Never run archived scripts unattended, increase limits to pass, infer physical success from accepted packets/counters, or treat source snapshots as passed tests. See [the current incident and ordered plan](../../../docs/SO101_INCIDENT.md).
