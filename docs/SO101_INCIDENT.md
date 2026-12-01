# Native collection integration incident

The active deliverable is the existing SO101 physical-leader collection workflow, then useful motor demonstrations and the appropriate Smart Swarm task. The broader laboratory acceptance programme is not a prerequisite. This incident is not closed: a current motion recording and final Mac-launcher acceptance remain outstanding.

## Installed state and entry

Installed Common backend/frontend: `5262a790183e8ac1da7cf567e9751b3e5281ade8`. The scoped release excludes the separately preserved, pending Tank-preview changes in the integration branch. Smart Swarm is pinned to `9ed0f18640b5386ad4a45f2c3c844989d2c94c3a`.

Studio's original installed Git baseline is `5c5c804` with preserved overlays. Thirteen runtime files match reviewed Studio source `1070d3d5aec38027213175b9ea8995290142e732`; its own environment reports LeRobot `0.6.1`. Original leader HardwareSource and teleoperation stop/handover functions are unchanged from the baseline. Do not equate an overlay receipt with resetting an installed checkout to that source HEAD.

Use the native Mac launcher and its supported origin:

`http://127.0.0.1:18490/lab?project=demonstrations&task=so101-placement`

The LAN HTTPS origin has a separate browser cookie and must not be substituted into Mac instructions. API authentication remains required. Expired authentication retains the task and never replays control or recording.

## Corrected integration boundaries

Homebrain's geometry prerequisite rejected ordinary raw recording after native control and preparation succeeded. Ordinary `human_motor_demonstration` capture now retains the pending geometry context without requiring scientific confirmation. Native device, calibration, ownership, STOP and recording checks remain authoritative. Distributed scientific admission is unchanged.

Completed native recordings previously lost Finish in the frontend or were rejected because the writer was inactive. Current recovery binds the accepted native dataset/session and exact completed episode, frame count and ledger hash. Repeated Finish is read-only for an already closed matching save; foreign, changed and incomplete outputs are not admitted. Ordinary automatic completion confirms the saved raw episode before review; dataset validation is an explicit batch action rather than an automatic job between attempts.

Unfocused tabs previously competed for the singleton control socket. They now release it and reconnect only the socket on focus, with no automatic native Start. Explicit native actions release retained editor focus; actual typing remains protected. Native ROSMASTER rejection details are displayed unchanged. Recording status waits for increasing native samples and displays the actual native duration. Ordinary task links and Smart saved-frame review before outcome confirmation now work.

Smart Start reuses one authoritative Common project snapshot instead of three. Fresh native status, input epoch, STOP generation and lease checks remain. Current GET measurements account for approximately 1.1–1.2 seconds of avoidable reads. The earlier measured server-intent-to-first-sample delay was 16.864 seconds, including 12.835 seconds before peer dispatch; that historical delay is not fully explained, and actual Mac click latency remains unmeasured.

## Saved output and actual verification

Native dataset `ds_a39ef3637e834250`, session `session_d1caef110723437b`, episode `ep_20261201T041944_bfecd937c4`: 849 frames / 30.01520455 seconds. Start and Finish commands were issued by Codex; native actor metadata is absent. All measured/requested/applied joint vectors are constant. All camera frames were compared and twelve positions throughout both camera sequences visually inspected; no placement is evidenced. This is a technical capture, not a human demonstration, successful placement, scientific history or eligible training sample.

The installed browser opened both original cameras, sought to frame 849 and reopened the same episode after reload. The Smart attempt was retained with the truthful technical reason and no invented outcome. Original native files are unchanged:

- episode manifest SHA256: `4a3a01147d2fb67f843b1a5be20a79b1ce3810d376a5de6fd58f7c66cef14c9b`
- frame ledger SHA256: `e966e6d49c73ba819b0b4b47c18fdfb840c459e45ded5343b0e98f1aa09f11ba`

Actual deployed non-actuating checks passed: ordinary task preparation in Physical leader, dataset binding, reload, saved-frame replay/seek/reload and expired-cookie return to the same task. Private receipt: `outputs/verification/immediate-installed-2026-12-01T02-33-37.890Z/report.json`. These were an authorized developer browser; the final installed Mac launcher still requires rechecking once reachable. Software regression coverage includes 421 Common Python tests and targeted browser cases; these are not physical evidence.

The separate 140-frame technical episode `ep_20261130T205941_d5928d0a4e` remains preserved. Its 2.316-point gripper displacement exceeded the private verifier's 1.5-point guard; that guard did not pass. Earlier partial joint measurements do not qualify every control or establish an elbow motor defect.

## Next useful collection

Card: `demonstrations/so101-placement`, “Place a cube in the marked box”. Prepared dataset: `ds_21e27774c25f4ff5`, “Homebrain Lab / development demonstrations”, top+wrist, Physical leader. Preserve source group `development` and split `unallocated`. The intended first batch is three separate pickup/carry/release/withdraw episodes, each within the native 30-second limit. Full task buttons are Enable control → Start recording → Finish recording → Review saved frames → Confirm outcome → Next task.

One setup fact needs an actual observation: identify the marked target box and a repeatable existing cube start reference. Coordinates and a successful outcome must not be invented. Reset only after native save and stop. This is useful native motor collection; distributed Smart Swarm admission has separate real station and observation prerequisites.

## ROSMASTER and Tank

ROSMASTER is charging and remains stationary. The existing remote pending-handoff fix was already present. The older Jetson packaging could have reintroduced the previous-enable error; only the reviewed `ae2ac39` agent/handoff patch was reconciled locally. Other installed dirty files, charging policy, kinematics and staged changes were preserved. Exact receipt is reviewed in Native `99b2babf4cb2f547fdbf85e6579a578bcf7824e4`. Twenty-four isolated installed-package checks passed; no new remote deployment or physical acceptance is claimed. Native recovery remains available.

Tank's persistent hum was reproduced through the original factory movement/release/STOP channel despite zero commands. The pinned Lite source's retained PWM at zero target is a supported firmware hypothesis; the live image is not yet identified. Offline source and OEM-preserving candidates exist, but no MCU firmware has been written.

A documented reset-release delay allowed read-only ROM identification: bootloader 0x31, PID 0x0413. The flash-size register request was outside the documented ROM-readable System-memory range; its generic error does not prove read protection. Tank then became unreachable after stock-service restoration; causation is not established. Next: restore network access, read the documented application flash, preserve two identical complete mapped-range backups and option-byte observations, verify the exact OEM identity and recovery procedure, then review the minimal repair. Never unprotect, blindly flash a compiler rebuild or invent SDK duty opcodes. The Mac is also currently unreachable; one physical wake/power request is pending.

Native controllers, camera ownership, calibration, datasets, models, STOP/watchdogs and numerical motion limits are preserved. No repository reset, backend replacement or complete-laboratory claim is made. The remaining work is actual attended recording acceptance, final Mac entry verification and a backup-qualified Tank repair.


## Resumed work with Tank powered off

Tank is intentionally off by the user. It is not a prerequisite for independent SO101 or ROSMASTER work. The Mac is required only for its final launcher/retained-browser acceptance, not independent implementation or deployed-page checks. The user resumed the active goal.

ROSMASTER's computer was reachable but its inert native agent unit was disabled and inactive. The existing user unit is now enabled and started; linger was already enabled. No acquire or motor command was issued. Native health/camera now return HTTP200, with read-only observation, zero measured velocity and no actuator ownership. The Common charging indication was synchronized to the already active native charging policy; motion remains inhibited.

Actual deployed stationary capture `62721cff10eb46d49f6976eb0fc57cf7` completed 30 seconds, saved and reopened after reload in the native sensor replay. It includes ROSMASTER RGB34/depth37 frames, both lidar streams58 samples each, IMU, servo feedback, odometry and battery. Actor is codex_agent, motion_commands_sent=false, training eligibility=false. Quality remains needs_review: RGB maximum gap2.56s and depth1.533s exceed the existing1.5s diagnostic review threshold. This does not qualify motion, training data or scientific histories. Private receipt: `outputs/verification/rosmaster-stationary-current-2026-12-01T02-56-09.769Z/report.json`.

Ordinary SO101 recovery now keeps the starting state until a positive authoritative native frame count exists; an open writer with zero samples must not prompt the operator to demonstrate. Finish remains available. The added regression and full421-test suite passed. No native driver, watchdog or movement limit changed.

## Ordinary collection and deferred batch validation

The Common adapter previously submitted native dataset-wide validation immediately after every ordinary SO101 raw save. That validator holds the native dataset lease while reading all images, so it can delay or reject the next recording even after the motors have stopped. The native collection workflow records a batch before requesting that validation.

For `demonstrations` cards with `human_motor_demonstration` intent, recovery now retains the exact authoritative save and enables saved-frame review, the observed outcome and the next independent attempt without submitting that job. Its instruction explicitly says native validation has not run. The existing Retry validation action still requests the native batch job. A raw save or an observed success alone earns no technical-pass or successful-motor credit; native training validation and scientific admission remain separate. Technical-check and Smart Swarm routes retain their existing behavior. This is a source change, not a deployment or physical acceptance result.
