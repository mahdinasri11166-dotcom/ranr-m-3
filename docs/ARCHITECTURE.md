# Architecture (4.84+)

## UI
- `AppHub` + ordered mixins (`hub_bootstrap.load_mixins_ordered`)
- `PageRegistry` maps page key → `_build_*` method
- `page_controllers` registers titles/groups

## Tools
- `agent_tools.TOOLS` registry
- `tool_gate.run_tool_gated` (approval + whitelist)
- `tool_manager.ToolManager` façade for UI/agent

## Inference
- `LocalEngine` / llama-server path
- `DualModelRouter` optional

## ARTEX
- `ArtexSession` planner + queue + dry-run + kill
