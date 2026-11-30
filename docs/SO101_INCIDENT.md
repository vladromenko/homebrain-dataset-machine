# SO101 integration incident: open

The physical Smart Swarm control → record → save → reopen route is **not yet qualified**. No test count, accepted command or historical encoder tick substitutes for that result. The long-term completion goal remains active. Immediate work is limited to restoring and verifying the native SO101/Smart collection route; new features, model experiments, architectural changes and nonessential refactoring are frozen. The user explicitly confirms nobody is beside SO101, so physical controller/recording starts and movement are not authorized now.

## Installed baseline and preservation

Use `/api/health` for the actual common backend/frontend identity; `deployment/components.json` pins the compatible native adapters. Studio is version0.1.0, original Git baseline5c5c804, with the exact installed adapter1070d3d. Explorer's original baseline89bba267 and local edits are retained; its current adapter is pinned in deployment/components.json, retaining charging guards5843ab7 and private room loader24d6a79. Smart Swarm467ec9f is consumed from an immutable detached source checkout. Mac entry: `http://127.0.0.1:18490/lab`; paired LAN entry: `https://homebrain.local:8443/pair`; native recovery: `http://homebrain.local:8020`.

No repository was reset. Calibration, SDK environment, PID/settings, numerical motion bounds, native leader controller and recorder remain unchanged. Raw data and failed attempts are preserved locally. Earlier evidence and detailed chronology are retained in [the incident archive](acceptance/archive/SO101-incident-20261129-history.md).

## Confirmed software repairs

Controller/writer handover now retains the input owner, sequence epoch and operation identity. Independent reproductions fixed expiry/ownership races; these are not asserted as the unknown historical interruption's cause. Native1070d3d preserves an already-neutral hold across TTL/accept. Previously, encoder noise could reanchor and creep the neutral target. Fresh press, STOP, disconnect and ownership change still clear obsolete targets.191 isolated cases ran against the actual private motor SDK with serial, camera and network access fenced. No limits were relaxed.

The ordinary robot workspace preserves an explicit per-attempt Physical leader / Touch keyboard choice and existing native wrist dataset selection. Actual preparation/reload retained133 original metadata/frame files. Smart recovery retained102 original files and its registered replacement. These checks never started hardware.

Smart Swarm now reports mode-specific current qualification. After an idle Studio restart, current live qualification is missing; unchanged validated saved calibration files are not fabricated as live measurements. The real page disables Prepare attempt with the dependency reason and offers Open station check. No human confirmation is invented.

Current common0a04e65 retains the native motor/recording owners. The ordinary and Smart camera entries use Studio preview; existing leader/wrist preparation preserves133native files. The generic UI now waits for the terminal native operation and displays its exact rejection. Action intent persistence awaits a worker thread instead of blocking the event loop; the actual1.2s rollback-only journal contention check returned11health responses during the wait, maximum83ms. Independent STOP dispatches native STOP before common audit and survives page cancellation; this has software-only evidence, with no physical STOP claimed.

The Smart retained task directly opens its exact original native recording. Actual50-frame playback/pause, seek, PNG/state/action equality and reload passed;102original files remained unchanged and its empty replacement stayed separate. This does not establish a new hardware recording or successful placement. Current authoritative evidence is in `deployment/acceptance/jetson/smart-retained-native-review-current.json` and `docs/ACCEPTANCE.md`.

## Physical evidence and precise remaining failure

Historical bounded checks measured shoulder pan/lift, wrist flex/roll and gripper in both directions, release and STOP. They do not qualify the latest installed controller. The elbow started near its upper bound:96.747° (raw3085), saved maximum97.275° (raw3091). Negative checks reached4ticks/0.351648° then rolled back; positive reached1tick/0.087912°. Goal delivery and status0 were observed. This is neither zero movement nor a proven motor fault; cause and interior-range response remain unqualified.

Historical ordinary technical episode `ep_20261129T193211_8a35c5e62d` / `ds_35be50d778f44dbb` saved109frames/3.72258s with cameras, state and actions. It does not qualify1070d3d. Smart episode `ep_20261129T211401_3b450f8015` / `ds_7eab44bba4a74b55` retains50neutral frames in quarantine: ownership was lost before the first recorded jog. Initiating heartbeat-loss cause remains unknown; generic `operator_abort` is not evidence of a human action. Replacement `so101-technical-hardware-check-attempt-2` uses a separate prepared empty dataset. All technical attempts remain excluded from placement outcomes, training demonstrations and scientific history.

A historical renderer-suspension experiment was invalid and exceeded its displacement bound; it is archived and retired. Do not repeat it. Actual affected movement checks require fresh attendance and the existing qualified free workspace; an old permission message is not indefinite attendance.

## Independent stationary milestone

With ROSMASTER and Tank charging, deployed Control/Record routes inhibit drive, arm, gripper and pan/tilt, and use the existing observation writer. Capture `e62242eecdff477b8a9c39a6bd22b9fb` saved15.06s/63,637,272serialized bytes; official MCAP readback and actual UI reopen after reload passed. Both RGB/depth cameras, Tank scan/IMU and source timestamps are present. Actor=codex_agent, REAL/TECHNICAL, outcome=unknown, training_eligible=false, motion_commands_sent=0. ROSMASTER lidar/odometry/joint feedback were absent. Clock pairing is partial and the common map is uncalibrated. Source/config guards are installed on Homebrain; onboard resident lifecycle/raw DDS protection is not claimed universally updated.

## Continuation

Previously completed simulation, room and stationary sensor capabilities remain preserved with their versioned evidence in the matrix. They do not qualify physical elbow motion. Optional expansion remains deferred until productive native collection is proven. Current station cameras have actual saved references; framing, inter-robot geometry and physical attendance remain unqualified.

The next physical check must stay in the existing qualified free workspace and within the unchanged limits: measure bounded joint/gripper commands in each permitted direction, release and STOP, then verify the same input owner before and during one native Smart technical recording. Wait for native save and inspect the original camera/state/action records after reload. Keep unknown outcomes and training exclusion; never bypass qualification or fabricate operator confirmation. No unattended start, recalibration, PID change, limit increase or expanded fleet trajectory is planned.

[Current compact capability matrix](acceptance/matrix.json) distinguishes software, simulation, stationary hardware and motion verification. Its complete previous history is archived. Unused generated outputs are archived with a relocation index; live source, calibrations and datasets stay in place. Current algorithm illustrations replace their presentation in place when actually regenerated, with previous files retained privately.
