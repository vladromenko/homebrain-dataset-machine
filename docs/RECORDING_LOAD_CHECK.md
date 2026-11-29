# Attended recording and assistant load comparison

Status: **prepared software; actual attended comparison pending a first saved/reviewed recording**. The harness never starts a recorder, controller, model, inference request or reservation. It never writes modality qualifications or enables a workload profile.

`evaluation/recording_load.py compare` reads existing Studio `episode.json` + `frames.jsonl`, or Explorer `provenance.json` + `research.jsonl`. It reads original sidecar timestamps and optional native validation receipts without opening images/video, modifying raw data or reconstructing native datasets. Missing observations, action-send times, camera clocks, watchdog data, writer backlog and memory remain unknown. Explorer action availability/effective times are not substituted for actual state-to-send latency. One-camera recordings have unknown pair skew.

The report includes frame periods and diagnostic capture gaps (default: intervals above 1.5 times the native requested period), camera age/skew/reuse/drop counters, actual state-to-action delay where recorded, backlog and available memory, native STOP generations/cleanup/error readbacks, and source/file/calibration/boot/configuration identities. The preserved available-memory floor is 8 GiB. Conflicting or absent identities remain explicit. A changed STOP generation or `devices_closed` readback does not prove a physical STOP.

Use predeclared native profile budgets and the saved baseline for attended review. A small fixture, previous-boot run, emulated browser or clean comparison report does not qualify physical recording under assistant load. Retain separate evidence for actual model response latency, disk I/O/thermal behavior, operator-observed STOP and the exact assistant modality/model settings. `--load-evidence` attaches an existing JSON receipt with its checksum; it does not execute that load.

## Passive sampling during an explicitly started native recording

Run this on Homebrain only after the operator has explicitly started the announced recording and its exact native recording identity is known. `--recording-id` is Studio's `recording.session_id`, Tank's native `session_id`, or ROSMASTER's active recorder episode identity. A missing active/thread-active flag, different identity, or a phase other than `recording` blocks sampling. The initial read is a GET of the fixed loopback native status endpoint. Each accepted sample reads RAM and whitelists existing status fields. A changed identity stops sampling; a terminal status for the same recording is retained once. The sampler does not start or restore activity. All output files are created exclusively; an existing output is never overwritten and missing parent directories are not created.

```sh
.venv/bin/python evaluation/recording_load.py sample \
  --owner studio --recording-id session_REPLACE_WITH_CURRENT_NATIVE_ID \
  --seconds 60 --interval 1 --output /existing/private/directory/baseline-status.jsonl
```

Repeat for the separately attended assistant-load recording, using a new output path. `--configuration-sha256` may carry the exact current workload readback hash; this is recorded as provided evidence and is not recomputed or approved by the sampler. Keep the matching configuration snapshot and explicit load description with the comparison.

```sh
.venv/bin/python evaluation/recording_load.py compare \
  --baseline /existing/native/baseline-episode \
  --candidate /existing/native/assistant-load-episode \
  --baseline-status /existing/private/directory/baseline-status.jsonl \
  --candidate-status /existing/private/directory/assistant-status.jsonl \
  --baseline-validation /existing/native/baseline-validation.json \
  --candidate-validation /existing/native/candidate-validation.json \
  --load-evidence /existing/private/directory/assistant-load-receipt.json \
  --output /existing/private/directory/recording-load-comparison.json
```

The comparison always returns `qualification_granted=false`. Review the retained measurements and remaining unknowns before any separately authorized qualification change. No unattended script or elapsed waiting period replaces the physical check.
