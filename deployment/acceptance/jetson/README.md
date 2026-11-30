# Existing Jetson acceptance harness

These preserved scripts run against the existing configured Homebrain workspace, not a clean workstation. Their local paths, deployment stage and installed environments must be reconciled before reuse. Credentials are read only from the existing private runtime and are not included. The browser guards permit only the explicit simulation actions and read-only physical status needed for their scope. They are not authorized physical-motion scripts.

`check-shared-mobile-arm-ui.mjs` provides actual deployed common UI/3D viewing, bounded virtual inputs, native three-camera save and reopen checks. `deployed-sim-rviz.mjs` exercises actual Open RViz, the authenticated separate view, paused/unowned world preservation and Close RViz while recording. `check-sim-mcap-offline.py` is explicitly a network-disabled serialization fixture; it cannot qualify native DDS, hardware or deployed recording. Original failure reports, video data, private room files and authentication material remain local.

The existing acceptance matrix records scope and remaining work. Deployment scripts preserve current files/configuration and refuse active native controllers, writers or simulation workers; never use them to reset a repository or deploy an unfinished checkpoint.
