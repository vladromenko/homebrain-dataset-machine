# Selective reuse in the existing workstation

| Primary reference | Reused or adapted | Boundary |
| --- | --- | --- |
| [LeLab](https://github.com/huggingface/leLab), [LeRobot GUI guide](https://huggingface.co/docs/lerobot/main/lelab) | Direct control, recording and retained browsing as separate visible operator actions; scene setup before an attended demonstration | Workflow reference. No LeLab service or new LeRobot hardware owner was installed. Existing calibration, mappings and writers remain authoritative. No upstream code was copied in this change. |
| [Foxglove layouts](https://docs.foxglove.dev/docs/visualization/layouts), [teleop](https://docs.foxglove.dev/docs/visualization/panels/teleop), [LeRobot visualization](https://docs.foxglove.dev/docs/getting-started/frameworks/lerobot) | Stable camera/control/record panels, targeted STOP and hold-to-move/release-to-neutral presentation | UI conventions only. Inputs pass through existing native leases; there is no new Twist publisher, account or required subscription. |
| [Rerun embedded web viewer](https://rerun.io/docs/viewer/integrations/embed-web) | Existing locally served React viewer remains pinned at 0.44 for derived replay and sensor inspection | Original MCAP and source clocks remain retained. Derived RRD is diagnostic, not a replacement raw store. |
| [OpenCode agents](https://opencode.ai/docs/agents/), [MCP servers](https://opencode.ai/docs/mcp-servers/) | Existing bounded roles, private typed tools and shared local model pool | No additional agent framework or supervisor. Model-generated claims never replace native state or project admission. |

The installed native environments and working robot stack are retained. Browser route tests use a separate loopback fixture whose Python process forbids outbound connections; it cannot become a second robot controller.
