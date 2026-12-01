# Native control and recording incident: scoped restoration

The previous long-term laboratory goal is blocked and has not been resumed. Current scope is the existing native controls and collection. The user confirms current attendance, mobile robots unplugged and sequential bounded tests. Native STOP, watchdogs, calibration, motor settings and numerical movement limits remain unchanged. Later explicit requests cover larger camera panes and the mini-screen; independent Tank lidar switching was cancelled before deployment.

## First Physical leader recording

`https://homebrain.local:8443/lab?project=smart-swarm&task=component-pilot-1`

The real deployed page prepared Physical leader with existing dataset `ds_a39ef3637e834250`; preparation survives reload. Start control is enabled, and Start recording waits for native control. The operator sequence is **Start control → Start recording → Finish and save → STOP SO101**. A human recording has not yet been saved or invented by the agent.

Smart `7bdbcb8` removes the added scientific station prerequisite from raw component-pilot leader collection. Native ownership, camera/device validation, dataset and mode binding, STOP generation and explicit Start remain authoritative. Unqualified saves retain their actual native output and remain scientifically pending and training-ineligible. Other modes and distributed gates are unchanged. The actual-page preparation and settled reload evidence is under private `outputs/verification/so101-leader-raw-prepare-*` and `so101-leader-prepared-settled-*`.

## Real SO101 evidence

Studio adapter remains `1070d3d`, LeRobot `0.6.1`. Original leader and recording mechanisms are retained. The human independently ran native leader following for 489 samples and closed control without a native error. This is native readback, not a fabricated operator confirmation or saved human demonstration.

Technical dataset `ds_c7f2ad4347a844a6`, episode `ep_20261130T205941_d5928d0a4e`, saved **140 real frames / 4.849 s**. Wrist-roll and gripper inputs, measured state and applied actions were recorded. Owner continuity, authoritative native save, camera/state/action readback, actual common playback/seek and reload passed. Actor=Codex, outcome=unknown, operator labels empty, training excluded. Gripper displacement 2.316 percentage points exceeded the verifier's 1.5-unit total-displacement guard; the native limit was unchanged. Do not describe that guard as passed.

Separate bounded checks measured both directions of shoulder pan/lift, wrist flex/roll and gripper, neutral-target stability and STOP closure. Elbow response near its upper boundary remains small: negative peak −0.351648°, settled −0.087912°; positive +0.087912°. Status was zero. This does not establish a motor fault or qualify interior-range response. No recalibration, PID change or limit increase occurred.

Public evidence: `deployment/acceptance/jetson/so101-current-scoped-hardware.json` and `so101-current-remaining-joints.json`.

## ROSMASTER boundary

A failed serial handoff retained a same-boot ownership snapshot. Native `ae2ac39` uses existing verified restore before a new explicit acquire, preserves snapshots on failure, rejects foreign serial owners and rolls back constructor failures. Only the reviewed functions were overlaid onto the older installed agent; unrelated differences were preserved.

The original bridge hung on default SIGTERM until its 90-second service timeout. A neutral SIGINT shutdown exited in 0.439 s. Its backed-up service drop-in now selects SIGINT; the installed old bridge received only the existing source's guard against duplicate `rclpy.shutdown()`. Command watchdogs and the native controller were not changed. Actual Homebrain Enable then succeeded. Encoder displacement was observed forwards/backwards/left/right; the first yaw check did not qualify, and opposite yaw remains untested. The user independently confirmed seeing ROSMASTER drive. Do not claim every control verified.

Original CubeBot Console 8090 remains a recovery mechanism. Its short forward request was rejected by the native obstacle guard (free distance −0.05825 m); zero output was not successful movement. Private backups, exact file hashes and logs are under `work/incident/mobile-sensor-boundary/`. The actual Homebrain report is `outputs/verification/rosmaster-attended-base-2026-11-30T18-51-04.606Z/report.json`.

## Tank, cameras and station

The user personally tested Tank and reported that it drives. No precise displacement or complete direction matrix is inferred. Native recovery pointer buttons had lost inline handlers through NiceGUI sanitization; `eff25fe` reconnects standard pointer bindings and preserves release/cancel/STOP. Its isolated real NiceGUI/Chromium check is UI evidence, not an additional physical-motion claim.

Idle Tank inspection found one Oradar owner, no competing motor controller/serial owner, zero last motor command and closed audio devices. The hardware fan ran at 2545 RPM, PWM75/255, 47.95°C. Fan and lidar are plausible audible sources; process data cannot prove the exact sound source. No cooling or lidar settings were changed. Cancelled toggle edits are preserved privately under `work/incident/deferred-lidar-toggle/`.

The mini-screen had an expired browser session and stale cameras/task. The existing observer-only Firefox process was closed gracefully, and the original local launcher obtained a fresh one-use handoff. A real screen capture then showed live ROSMASTER video and status refreshing every two seconds. Display remains 1024×600, inverted for its mounting. No robot service was restarted for this repair.

Camera CSS removes the 250/280-pixel caps and lets lone cameras span the recording grid. Native acquisition remains unchanged. Preview checks cover desktop/mini/phone layouts, STOP visibility and overflow; deployed verification is recorded separately.

## Tests, preservation and remaining work

No repository reset or old-main checkout was used. Dirty installed checkouts, recovery interfaces, calibration, SDK environments and saved data are retained. `/api/health` identifies the installed common backend/frontend; `deployment/components.json` pins review sources. Private overlay receipts record the actual installed hashes.

Leader separation passed 111 focused Smart tests, common360 tests, three frontend guard cases, syntax checks and the frontend build. Native pending-handoff changes passed 33 affected checks and reproduced both regressions against prior source. Native pointer and shutdown fixtures passed. Software fixtures are distinct from physical evidence.

Remaining: inspect the first actual human Physical leader save; verify still-unproven ROSMASTER controls within attended bounds; investigate elbow interior response only if needed for the new manual mode. Distributed histories and scientific admission follow a successful human collection with real observations. Shared sensor collection still has an unresolved ROSMASTER source omission and Tank camera gaps; it is not fully qualified.

Prior detail is preserved in [the incident archive](acceptance/archive/SO101-incident-before-scoped-restoration-20261130.md). No complete-laboratory acceptance or scientific result is claimed.

## Ordinary collection and deferred batch validation

The Common adapter previously submitted native dataset-wide validation immediately after every ordinary SO101 raw save. That validator holds the native dataset lease while reading all images, so it can delay or reject the next recording even after the motors have stopped. The native collection workflow records a batch before requesting that validation.

For `demonstrations` cards with `human_motor_demonstration` intent, recovery now retains the exact authoritative save and enables saved-frame review, the observed outcome and the next independent attempt without submitting that job. Its instruction explicitly says native validation has not run. The existing Retry validation action still requests the native batch job. A raw save or an observed success alone earns no technical-pass or successful-motor credit; native training validation and scientific admission remain separate. Technical-check and Smart Swarm routes retain their existing behavior. This is a source change, not a deployment or physical acceptance result.
