SO101 integration status and remaining work: [incident checkpoint](docs/SO101_INCIDENT.md).

# Homebrain Lab — robotics dataset workstation

Homebrain Lab is one local operator workspace over the existing SO101 Studio and Explorer robotics backends. It brings task selection, human control, native recording, validation, evidence review, simulation and an English assistant into the same application. It extends this repository's original independent Homebrain assistant; it is the same project.

**Operator entry:** open the Homebrain Mac icon, then use `/lab` through its authenticated SSH connection. The Homebrain service listens only at `http://127.0.0.1:8090/lab`. Opening that address on a different computer requires the launcher tunnel; the application does not expose an anonymous LAN control endpoint.

[Mac launcher download](https://github.com/vladromenko/robot-lab-menu/releases/download/v0.2.0/Homebrain_Mac_0.2.0.zip) · [Russian operator guide](docs/OPERATOR_RU.md) · [Acceptance evidence and remaining attended checks](docs/ACCEPTANCE.md) · [Deployment and rollback](docs/DEPLOYMENT.md)

## Direct control

The landing screen shows **SO101, ROSMASTER and Tank**, each with **Control, Record, Sensors and Simulation**. Choose **Control → Start control** to use the existing native controller without creating a native dataset or collection. A large live camera stays beside the controls; the assistant collapses to give it room. SO101 follows the physical leader arm. Tank and ROSMASTER also provide press-and-hold direction buttons, keyboard and gamepad input. ROSMASTER arm and leader/mirror controls are in ordinary control. **Stop control** releases the owned controller; the header labels its STOP target and provides a separate **Stop all**.

Starting is cancelled on focus loss, tab hiding, target change or STOP. The STOP generation captured before preparation and the current input identity must still match before native enable. An active attempt is resumed rather than replaced.

Routine assistant questions about the next step, saved data, camera availability and a recorded operator-rejection reason use actual native readbacks: the latest four-question check took 0.12–0.56 seconds. Complex source investigations use the local model and remain slower: the measured comparison improved from 11.1 to 6.6 minutes. See [model and resource evidence](docs/MODELS_AND_RESOURCES.md) for the tested profiles and rejected GPU candidates.

## First recording

1. Open **SO101 → Control** and put one cube and an open container inside both **Workspace camera** and **Gripper camera** views.
2. While attending the physical robot, choose **Start control** and verify the native leader/follower and STOP procedure. This step creates no dataset.
3. Choose **Record** beside **Stop control**. This explicit recording intent creates/reuses the native development dataset and starts its writer. If the overview changed, review the fresh framing and choose **Confirm reframed view** first.
4. Demonstrate one placement. Choose the observed outcome and assistance state, then **Finish recording**. Studio retains source timestamps and calibration provenance.
5. Wait for **Checking**. The same workspace keeps the saved attempt and **Confirm outcome**, recovery and retry controls. A raw save is not scientific admission.
6. Choose **Confirm outcome → Next task → Choose next recording**. A lost response requires **Reconcile native state**; a new Start is never silently substituted.

The same shell provides native Tank docking and ROSMASTER docking/placement tasks. Smart Swarm adds its own staged instructions, timed observations, witness cameras, decision sealing and evaluator reveal. Its facade remains the authority for allocations, scientific gates, admission and splits. Study tasks remain gated until its actual development and station qualification requirements are met.

A raw save, technical integrity, successful unassisted motor demonstration and admitted scientific story are different results. The UI and journal retain these distinctions. An interrupted attempt is retained for inspection; reconnection never resumes movement automatically.

## Technology and purpose

| Technology | Contribution to the workstation |
| --- | --- |
| React 19, TypeScript, Vite 7 | One static, typed operator application served by FastAPI; no permanent frontend development server. |
| shadcn/ui, Radix, Tailwind 4, Lucide | Consistent controls, dialogs, keyboard focus, task layout and visible STOP. |
| assistant-ui custom runtime | Embedded text and voice conversation connected to the actual local agent runtime. |
| FastAPI, Pydantic, generated JSON Schema/TypeScript | `homebrain.lab.v1` contracts shared by buttons, orchestration and permissioned tools. The frozen `robot-platform/1.0.0` scientific contract remains separate. |
| SQLite WAL | Durable UI sessions, idempotent operation intents, uncertain outcomes, event cursors, one-use launch tickets and common memory. Native services still own actuator/writer state. |
| Existing SO101 Studio and Explorer | Original controllers, leader mappings, watchdogs, STOP, LeRobot writers/exporters and validation. Additive adapters do not instantiate another recorder or hardware owner. |
| Native ROS2 / MCAP and Rerun 0.44 | Namespaced sensor observations and a locally served replay/3D viewer. RRD is a derived diagnostic view; original MCAP stays in its native store. Unknown world transforms remain unknown. |
| Existing lidar snapshots + bounded NumPy/HTTP readback + SVG | Live distances and sensor-local polar plots. Shared request-driven reads at most twice a second preserve source age, invalid returns and both ROSMASTER scanners. No additional sensor owner or recorder. |
| Existing individual/shared MuJoCo workers | Original CAD/models, simulation ownership and supported controls. Simulation namespaces and datasets remain distinct from physical robots; dynamics are not hardware calibrated. |
| OpenCode V2 2.4.2 + llama.cpp + Qwen3-4B CPU | Real local model/tool loops, bounded roles and server-issued specialist sessions sharing one model pool. Shell/edit/web permissions are denied. No cloud model is required. |
| SQLite FTS5 + incremental approved-source indexing | Revision/hash-bearing repository evidence and scoped memory retrieval; changed/deleted files update the index. Credentials and raw datasets are excluded. |
| faster-whisper tiny.en int8, VAD, Piper | Local English push-to-talk, robotics vocabulary hints and spoken responses in the Mac browser or an explicitly selected local output. Server voice mode is opt-in and half duplex. |
| Linux udev, sysfs, ALSA, V4L2 | Persistent USB video/audio identities, physical USB parent association, ownership checks, discovery, fallback input and reconnect recovery. |
| OpenCV ORB/CLAHE/RANSAC, ArUco/PnP | Conservative stationary-reference checks, exposure/focus ambiguity handling and measured-marker geometry. No metric workspace is invented from an uncalibrated image. |

Versions are pinned in [frontend/package-lock.json](frontend/package-lock.json), [requirements.lock](requirements.lock) and the optional runtime manifests. Optional inference/viewer environments are separate from the native robot environments. OpenClaw was inspected as an alternative; it is not installed as a competing Homebrain supervisor. OpenCode's native built-in delegation did not pass the bounded local-model probe; Homebrain issues actual bounded child runtime sessions instead of trusting model-invented session IDs.

`npm ci && npm run build` in `frontend` produces the operator assets and their build manifest. `/api/health` identifies the backend commit, frontend commit and verified asset hash. Missing assets produce an actionable service page; legacy recovery is explicitly available at `/legacy`. The browser shows build identity and mismatches. See [selective reuse](docs/SELECTIVE_REUSE.md) for the upstream patterns retained in this interface.

## Assistant memory

The assistant receives a server-validated `ViewContext` identifying the viewed robot, camera, route, namespace and optional project/task. Its composer labels this view separately from the retained recording. Switching a view grants no motor authority. Operator previews issue bounded keyframe references with image hashes and source age; visual tools are bound to that source. Availability questions stay fast. Scene questions use SmolVLM directly through the background queue, without a Qwen tool-planning detour, and report their source/capture estimate and uncertainty. Dark images are declined without invoking vision. These interpretations are not research-policy inputs or scientific validation.

Routine status and saved-receipt questions use typed native readbacks. Deep source investigations return an immediate acknowledgement and appear in **Background investigations** with progress, cancellation and retained results/evidence. They share the existing model pool and may still take minutes on the CPU baseline. Background roles cannot change motor, recording or project state. Interrupted jobs remain interrupted after restart; no robot operation is resumed. Native workload/memory admission still applies to model execution. English local voice releases its listening loop after the acknowledgement and announces a later result; muting interrupts only Homebrain's own playback process.

Assistant memory uses **scoped lexical FTS5 retrieval**. Project, device, task, supersession and expiry are applied before the result limit; the actual question ranks the remaining notes. Global preferences are retained alongside relevant scoped knowledge. No separate semantic encoder is enabled by this path. Explicit requests such as “Remember that I prefer short English replies”, “Remember for this robot: …”, “Correct note 12: …” and “Forget note 12” use deterministic typed operations. Settings also provides correction/removal. Corrections preserve the original scope and source/camera invalidation dependencies. Operator notes never override current native observations or authorize movement.

## Lidar readings

Mobile robot **Control** and **Sensors** include **Lidar distances**: nearest valid return in metres, valid beam count, source age and a polar plot of returns within 5 m. Tank has `scan`; ROSMASTER has `scan` and `scan_rear`, preserving native names rather than inventing orientation. The nearest number uses the complete valid scan, including returns outside the plot window. Readback uses existing observers and the existing ROSMASTER agent when available; it never acquires a controller or starts recording. Invalid returns are gaps. Data older than the native 1 s requirement lose their distances/plot, and disconnection retries automatically. These sensor-local readings are observations, not qualified collision avoidance or a world-position estimate.

## Camera and audio

The connected Logitech C920's video and microphone interfaces were associated with the same physical USB parent and serial using Linux discovery. A real eight-second ALSA capture ran while both native camera previews continued. This establishes video acquisition, microphone availability and concurrent transport, **not English speech accuracy**: no attended reference utterance was present in that capture.

C920 video is currently owned by Studio. Homebrain consumes its read-only top view and preserves the native stream configuration. Its standalone acquisition profile requests 1280×720 at 5 fps; a shared native owner's resolution remains authoritative. Higher-resolution detail capture must use an authorized owner profile, rather than silently opening another device handle or changing an active scientific recording.

Audio selection uses persistent `/dev/snd/by-id` identities and discovers the actual ALSA PCM interface. Authorized external microphones can take priority; the authorized C920 remains a fallback. A newly discovered input is visible before permission is granted. **Settings → English robotics speech test** measures word error rate against a real spoken reference, including SO101, ROSMASTER, LeRobot, MuJoCo and ACT terminology. No fabricated accuracy score is shipped.

Camera movement invalidates dependent geometry and triggers English guidance and a framing recheck. Focus breathing or insufficient stationary texture suspends geometry without asserting physical movement. The current implementation detects ArUco markers; AprilTag is discussed in [camera geometry notes](docs/CAMERA_GEOMETRY.md). Markers are optional for initial recording. Metric geometry requires actual intrinsics, marker dimensions and fixed reference coordinates.

## Ownership, recovery and resources

- Studio and Explorer remain authoritative hardware owners. Starting Homebrain does not acquire actuators. Camera ownership is never taken over during a native service restart.
- Focused browser packets extend native control leases. Chat focus/modal entry clears held inputs; blur, tab hiding, target change, gamepad loss and disconnect release owned control. There is no synthetic backend heartbeat.
- Operation intents are persisted before effects. Duplicate keys return the same operation. A lost response becomes **unknown** and requires authoritative reconciliation; Start is never blindly repeated.
- A Finish accepted by the native writer continues finalization after browser loss. Earlier connection loss follows native watchdogs and retains partial evidence.
- USB recovery reopens only the previously authorized camera identity at an idle native boundary. It does not resume recording or control.
- Idle / Recording / Training resource profiles retain the existing 8 GiB available-memory reservation. Conversational inference during physical recording remains gated until an attended recording-under-assistant-load qualification passes. Optional indexing, visual inference, replay derivation and checks yield first.
- Raw datasets remain in their native locations. Shared catalogs contain references and receipts. There is no bulk migration or new raw dataset format.

The full task latency measurements, failed comparisons and model provenance are in [local models and resources](docs/MODELS_AND_RESOURCES.md).

See [acceptance status](docs/ACCEPTANCE.md) for the difference between implemented paths, native read-only checks, replay/synthetic tests and physical checks still awaiting an operator.

## Source layout

```text
frontend/                    React operator workspace and assistant-ui
homebrain/lab/               common contract, journal, workflow and recovery
homebrain/native_adapters/   fixed native transports and browser control bridge
homebrain/project_adapters/  real Smart Swarm facade transport/presentation
homebrain/agent_runtime/     OpenCode adapter, scoped MCP tools and investigation
homebrain/{audio,vision,...} reused local media, memory and resource modules
contracts/                  canonical schemas and launcher descriptor schema
native_patches/             narrow tested native backend adapters
handover/                   portable descriptor examples, never credentials
```

## Development and installation

The deployed Homebrain installation is configured once with private native service/device profiles. Operators do not enter paths, ports or camera indices for each attempt. A new installation must supply its own native station profiles and model locations; workstation-specific configuration, credentials, media, model weights and runtime databases are excluded from Git.

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.lock
npm ci --prefix frontend
npm run build --prefix frontend
.venv/bin/python scripts/generate-contracts.py
.venv/bin/python -m pytest -q
node --check homebrain/static/app.js
```

For a separate developer installation, `scripts/install.py --work /absolute/private/work` verifies the pinned model assets, builds the pinned CPU runtime and installs the locked OpenCode packages in that private directory. Configure the native station profiles before starting the service. The deployed workstation already has these dependencies; operators use the Homebrain icon.

Linux OpenCV/NumPy and the installed native robotics environments are prerequisites on the Jetson. Do not upgrade the OS, JetPack or native environments to install this UI. Apply only the reviewed matching-baseline native adapter patches at an idle boundary; [deployment instructions](docs/DEPLOYMENT.md) describe verification and rollback.

Homebrain Lab is independent of the scientific recording pipelines. Its assistant knowledge, voice and diagnostic derived views are operator aids, never automatic scientific-policy inputs. DogFleet source, data, environments and compute are excluded entirely.
