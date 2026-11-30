# SO101 integration incident: open

The physical Smart Swarm control → record → save → reopen route is **not yet qualified**. No test count, accepted command or historical encoder tick substitutes for that result. The long-term completion goal remains active; independent stationary sensors, simulation and private room work continue.

## Installed baseline and preservation

Use `/api/health` for the actual common backend/frontend identity; `deployment/components.json` pins the compatible native adapters. Studio is version0.1.0, original Git baseline5c5c804, with the exact installed adapter1070d3d. Explorer's original baseline89bba267 and local edits are retained; its current adapter is pinned in deployment/components.json, retaining charging guards5843ab7 and private room loader24d6a79. Smart Swarm467ec9f is consumed from an immutable detached source checkout. Mac entry: `http://127.0.0.1:18490/lab`; paired LAN entry: `https://homebrain.local:8443/pair`; native recovery: `http://homebrain.local:8020`.

No repository was reset. Calibration, SDK environment, PID/settings, numerical motion bounds, native leader controller and recorder remain unchanged. Raw data and failed attempts are preserved locally. Earlier evidence and detailed chronology are retained in [the incident archive](acceptance/archive/SO101-incident-20261129-history.md).

## Confirmed software repairs

Controller/writer handover now retains the input owner, sequence epoch and operation identity. Independent reproductions fixed expiry/ownership races; these are not asserted as the unknown historical interruption's cause. Native1070d3d preserves an already-neutral hold across TTL/accept. Previously, encoder noise could reanchor and creep the neutral target. Fresh press, STOP, disconnect and ownership change still clear obsolete targets.191 isolated cases ran against the actual private motor SDK with serial, camera and network access fenced. No limits were relaxed.

The ordinary robot workspace preserves an explicit per-attempt Physical leader / Touch keyboard choice and existing native wrist dataset selection. Actual preparation/reload retained133 original metadata/frame files. Smart recovery retained102 original files and its registered replacement. These checks never started hardware.

Smart Swarm now reports mode-specific current qualification. After an idle Studio restart, current live qualification is missing; unchanged validated saved calibration files are not fabricated as live measurements. The real page disables Prepare attempt with the dependency reason and offers Open station check. No human confirmation is invented.

## Physical evidence and precise remaining failure

Historical bounded checks measured shoulder pan/lift, wrist flex/roll and gripper in both directions, release and STOP. They do not qualify the latest installed controller. The elbow started near its upper bound:96.747° (raw3085), saved maximum97.275° (raw3091). Negative checks reached4ticks/0.351648° then rolled back; positive reached1tick/0.087912°. Goal delivery and status0 were observed. This is neither zero movement nor a proven motor fault; cause and interior-range response remain unqualified.

Historical ordinary technical episode `ep_20261129T193211_8a35c5e62d` / `ds_35be50d778f44dbb` saved109frames/3.72258s with cameras, state and actions. It does not qualify1070d3d. Smart episode `ep_20261129T211401_3b450f8015` / `ds_7eab44bba4a74b55` retains50neutral frames in quarantine: ownership was lost before the first recorded jog. Initiating heartbeat-loss cause remains unknown; generic `operator_abort` is not evidence of a human action. Replacement `so101-technical-hardware-check-attempt-2` uses a separate prepared empty dataset. All technical attempts remain excluded from placement outcomes, training demonstrations and scientific history.

A historical renderer-suspension experiment was invalid and exceeded its displacement bound; it is archived and retired. Do not repeat it. Actual affected movement checks require fresh attendance and the existing qualified free workspace; an old permission message is not indefinite attendance.

## Independent stationary milestone

With ROSMASTER and Tank charging, deployed Control/Record routes inhibit drive, arm, gripper and pan/tilt, and use the existing observation writer. Capture `e62242eecdff477b8a9c39a6bd22b9fb` saved15.06s/63,637,272serialized bytes; official MCAP readback and actual UI reopen after reload passed. Both RGB/depth cameras, Tank scan/IMU and source timestamps are present. Actor=codex_agent, REAL/TECHNICAL, outcome=unknown, training_eligible=false, motion_commands_sent=0. ROSMASTER lidar/odometry/joint feedback were absent. Clock pairing is partial and the common map is uncalibrated. Source/config guards are installed on Homebrain; onboard resident lifecycle/raw DDS protection is not claimed universally updated.

## Continuation

Current42bf6b3/D60 actual individual simulations saved/reopened SO101751frames(all6joints both directions plus pointer gripper), ROSMASTER706frames(all9channels both directions) and Tank132frames. Current shared mobile-arm group ebf5c0ffe57b4dbfb31cc864d9822b41 saved382 synchronized frames per camera; all1146 decoded and all3 replayed after reload. Unselected SO101 goals no longer reanchor at robot selection. A native input-expiry409 now clears held input while retaining the verified writer owner; the intentionally delayed-command check passed without replaying that command. Current9-channel process crash/recovery also passed19frames per camera with unchanged raw tails. All are SIM/TECHNICAL, not physical elbow evidence. Shared STOP/reset/restore boundaries also passed on9ea8ce8/01ebb3c, with accurate native causes,180 decoded frames and nine actual replays after reload; old inputs did not resume. Next complete room/sensor/RViz and resource/learning acceptance. Current stationary top/wrist previews are dark and do not qualify framing; native camera-only readback reports no exposure/focus writes at stream setup. Current scene lighting/occlusion/exposure cause is unproven. Preserve the original leader/native recovery path. Fresh attendance is required for affected bounded SO101 encoder/release/STOP checks and a real Smart technical recording; no unattended motion, recalibration or increased limits.

[Current compact capability matrix](acceptance/matrix.json) distinguishes software, simulation, stationary hardware and motion verification. Its complete previous history is archived. Unused generated outputs are archived with a relocation index; live source, calibrations and datasets stay in place. Current algorithm illustrations replace their presentation in place when actually regenerated, with previous files retained privately.
