# SO101 integration incident checkpoint — 2026-11-29

Status: OPEN. The original native leader/recovery path is preserved. No hardware fault has been established. New features, model experiments, architecture changes and nonessential refactoring remain frozen. The robot was left stopped, with native devices closed.

This checkpoint preserves the implementation, failed checks and remaining work. It does not assert that all controls or the Smart Swarm recording route are ready.

## Installed state at the continued-work checkpoint

| Component | Installed revision |
|---|---|
| Homebrain backend / frontend 0.2.0 | `6db939fcdcf9142e84d019217a4057caa168605f` |
| Native Studio 0.1.0 Git baseline | `5c5c8043668db08601b68f1c0fa11a0c77e3dbc2`, with preserved local adapter files |
| Exact installed native adapter | `1320bf0cc2f75fbaf7583f67e2fb3b8a6ab89a14` |
| Smart Swarm facade | `dd53442139e7d11f13068b7f87078ed1825fcd28` (see the authoritative full pin in `deployment/components.json`) |

The installed release is immutable and separate from this documentation commit. The Mac entry is `http://127.0.0.1:18490/lab`. The native recovery console remains `http://homebrain.local:8020`.

Three calibration files and 208 pre-existing metadata/frame-manifest files were checked unchanged. Repositories were not reset. Existing datasets, configuration, local changes and history were retained. Raw datasets, credentials, environments and private runtime logs are not included in Git.

## Confirmed fixes

- Preserve fractional manual target accumulation and native quantized command references.
- Load the existing motor SDK before offering control, without opening hardware.
- Recognize recorder ownership during controller/writer handover.
- Keep passive status polling out of the input reader.
- Retain the operation identifier through compact pending responses; avoid `/operations/undefined`.
- Use the complete native resource inventory when preparing recording.
- Separate agent-operated technical hardware checks from placement demonstrations.
- Latch a fresh measured neutral pose on release/expiry instead of continuously reanchoring the goal to subsequent drift. Clear obsolete moving targets/references; retain the same native bounds.
- Queue one passive servo-register readback on the existing native owner, after its ordinary send; no additional serial owner or register writes.
- Correct the Smart Swarm technical preflight: an absent `stop_errors` field on a running controller is not a reported STOP failure.

The numerical movement limits, motor gains and calibrations were not increased or changed to pass a check. The tested manual path retains 2 degrees per arm step/tracking lead, 3 percent calibrated gripper range and 45 degrees/second native speed; the tested manual precision mode uses 7.5 degrees/second.

## Hardware observations and failed checks

Ordinary SO101 and Smart Swarm station point checks measured both directions of shoulder pan/lift, wrist flex/roll and gripper. Each input was released; STOP closure was checked. These are bounded point checks, not a qualification of arbitrary trajectories.

Elbow starts near its positive calibrated boundary: approximately 96.747 degrees (raw 3085), with a saved upper bound of 97.275 degrees (raw 3091). Repeated negative checks measured a peak response of four encoder ticks (0.351648 degrees), followed by rollback; positive checks measured one tick (0.087912 degrees). These small responses must not be described as zero movement or as a proven hardware fault.

Passive readback confirmed that the motor receives the goal: during a negative point check Goal_Position was 3059 and Present_Position 3081, with Status 0 and no read errors. This establishes goal delivery, not achievement of the requested position. Raw current/load values are uncalibrated SDK values, not measured force.

A test of renderer suspension was invalid: CDP did not suppress outgoing held-key packets, and the displacement guard was evaluated too late. Wrist roll was observed to move at least 12.484 degrees, exceeding the test bound. The robot was stopped and devices closed. The failed evidence is preserved and the scenario retired. A subsequent one-packet expiry/page-close/reload check passed without automatic restart.

One complete ordinary technical episode was saved and reopened: `ep_20261129T193211_8a35c5e62d`, dataset `ds_35be50d778f44dbb`, 109 frames / 3.722582125 seconds. Both cameras, measured state and transmitted actions were inspected. Writer-owned wrist/gripper control, release, STOP, save and reload were verified in separate recorded checks. The actor is `codex_agent`; outcome remains unknown; the recording is excluded from training demonstrations and scientific history.

The real Smart Swarm recording is **not yet verified**. Its isolated diagnostic task uses a separate dataset (`ds_7eab44bba4a74b55`) and preserves placement qualification/history. First attempt: the added preflight wrongly rejected the running controller because `stop_errors` was absent; this has been fixed. Second attempt: the test stopped before recording because its pre-record wrist check measured +0.087912 degrees against a script threshold of >0.1 degrees. No Smart Swarm hardware episode was saved in these attempts. The latter is a test acceptance failure requiring investigation, not evidence that the arm is broken.

## Next work, in order

1. Inspect accepted input timing and fresh measured traces for the pre-record point check. Separate a too-short pulse or unsuitable acceptance threshold from a controller defect. Evaluate actual encoder quanta and directional response; never relabel zero movement as success or lower a criterion solely to conceal a defect.
2. Recheck the affected manual/release path with the existing measured-state, range, speed and tracking-error bounds. Preserve the native leader path. Do not alter PID, recalibrate or increase limits. If another starting pose is physically necessary, request only that concrete physical action with all motors stopped.
3. In the actual deployed Smart Swarm technical task, explicitly Start control, hand ownership to the existing native writer, perform only the already authorized bounded point inputs, Finish and wait for the authoritative native save.
4. Reopen after a page reload; inspect original camera files, measured states, transmitted actions and timestamps. Verify release/STOP and ownership. Record the real actor and observations, with no invented human confirmation, placement outcome, training demonstration or scientific admission.
5. Repeat only checks affected by a specific fix. Preserve failed attempts and original data. Publish the compatible source pins and the resulting evidence before claiming the incident closed.

Remaining Homebrain/Swarm requirements are preserved in the backlog and stay frozen until this incident is qualified.

## File and media handling

Unused generated intermediates and historical reports belong in a separate archive directory, with a relocation index. Live source, calibration, datasets and recovery configuration stay in place. If an algorithm restart produces current images or GIFs, replace the corresponding illustrations and retain their existing presentation without comparative replacement wording; preserve prior files in the archive. This preference does not request an algorithm/model experiment.

Local detailed evidence and native raw episodes are retained on Homebrain. The publishable checkpoint contains code, adapter patches, version pins, a compact evidence summary and this remaining-work plan, not private runtime credentials or raw datasets.


## Continued acceptance work

The final system requirements are preserved in `acceptance/FINAL_REQUIREMENTS.txt`; `acceptance/matrix.json` is the internal in-progress checklist, not a declaration of readiness. The long-term task remains active. Current attended motion permission does not grant indefinite unattended permission on automatic continuations. The productive native leader route has priority and remains independent of optional manual qualification.

At native adapter 1320bf0, passive register inspection found elbow Position mode0, torque enabled1 during the explicit check, P/D/I 16/32/0, CW/CCW dead zone1/1 and torque limit1000. These values were read, not changed. Two preceding explicit Starts had no status packet on the unchanged SDK Torque_Enable write for motor2 and both closed devices without STOP errors; a subsequent diagnostic Start and both bounded elbow checks succeeded in starting. This does not establish the cause of the earlier transient Start failures. Elbow responses remain small near the positive calibrated boundary and are not full control qualification.

The 2026-11-29 18:13:49 UTC Smart technical attempt passed a measured negative wrist precheck and acquired the native writer as session `session_99c0607895b348bf`. The writer captured 50 real frames, then the native STOP generation changed before the first recorded jog. Episode `ep_20261129T211401_3b450f8015` is retained as **incomplete in quarantine**, with native reason `operator_abort`, no operator labels and no nonzero recorded manual inputs. It is not a completed Smart recording or training demonstration. The first authority-loss boundary remains under investigation; the common control transport now retains release reasons and browser-packet age for precise correlation. No watchdog timeout, motion limit or ACK requirement was relaxed.

The installed ordinary SO101 workspace was passively opened with Physical leader selected: Start control was enabled, independent STOP visible, and original Studio recovery console/cameras remained available. No physical leader movement or leader demonstration was asserted. Source/build6db939f also matches the Mac tunnel health response.


Smart Swarm recovery revision7882696 retains the exact interrupted technical attempt and offers an explicit registered replacement, without replaying Start/Finish or changing scientific progress. This is a recovery fix, not a claim that the real hardware recording route passed. Published peers are now always consumed from detached revision checkouts, including when the owner's source happens to be clean, so later source edits cannot change the active facade through lazy imports. The running build remains identified by /api/health and the deployment evidence; documentation-only commits do not imply an application restart.


## Ownership and recovery checkpoint

Common681d93e, native28eb794 and Smartbea48fc were installed and passively inspected. The ordinary Physical leader option and independent native recovery remain available. Real Smart hardware recording remains NOT VERIFIED. The quarantined 50-frame attempt and its unknown initiating heartbeat-loss cause are preserved. The generic native `operator_abort` field does not establish that a human initiated STOP.

Separate inert reproductions exposed and fixed native expiry/owner races, held-input resumption after expiry, browser sequence reset on writer rebind, and delayed browser cleanup affecting a newer same-session operation. Native28eb794 passed123 cases with serial, camera and network access fenced; common2f7a917 passed201 cases. These results establish their stated software scope only. No movement limit, PID, calibration or watchdog timeout was increased.

The actual681d93e UI retained the interrupted technical attempt, prepared its registered replacement on a separate empty native dataset, and reopened that replacement after reload. All102 original episode files remained unchanged. No Start control or recording was performed during recovery. Current physical checks require a fresh attended station; independent passive/software work continues under the active final-acceptance goal.
