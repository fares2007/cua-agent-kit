---
name: hybrid-blender
description: Use when operating Blender through both cua-driver computer use and Blender's native Python/MCP channel. Covers embedded bpy automation, socket add-on safety, viewport verification, and asset/scene validation.
metadata:
  app_id: blender
  native_channel_type: embedded-python-and-mcp-socket
  validation: docs-only
  platforms: windows-macos-linux
---

# Hybrid Blender

Blender has a first-class embedded Python API (`bpy`) and an official experimental MCP integration built around a Blender add-on/socket bridge. Use native Python/MCP for exact scene operations; use CU for visual truth, splash/update/preferences dialogs, viewport interaction, and add-on UI gaps.

## Scope and ownership

Treat `.blend` files as user work. Prefer an agent-owned scratch scene/file. Never save over, delete, publish, or overwrite packed assets/render outputs without explicit confirmation.

## Channels

### CU channel: cua-driver

- Bind exact Blender `(pid, window_id)`.
- Blender is heavily custom-rendered; many viewport and panel details may not appear in UIA. Use screenshots/`zoom` for visual evidence and fresh element tokens where UIA exists.
- Startup splash, file recovery, add-on warnings, render modal state, and unsaved-file prompts are CU evidence.

### Native channel: embedded Python / MCP socket

Two possible native routes:

1. **Embedded `bpy`** inside Blender scripting/workspace or startup scripts. This is the authoritative object model when running inside Blender.
2. **MCP/socket bridge**: Blender's experimental MCP integration uses an MCP server plus a Blender add-on that executes operations inside Blender. The community reference implementation commonly uses a localhost socket (often port 9876). Port collision with other localhost bridges is possible; verify which app owns a port before use.

Useful `bpy` concepts:

- `bpy.context.scene`, `bpy.context.object`, `bpy.context.selected_objects`
- `bpy.data.objects`, `bpy.data.meshes`, `bpy.data.materials`, `bpy.data.cameras`, `bpy.data.scenes`
- `bpy.ops` for operators; direct data API for deterministic construction where possible
- object transforms (`location`, `rotation_euler`, `scale`), mesh vertex/polygon counts, modifiers, materials, cameras, lights
- render settings and `bpy.ops.render.render(write_still=True)` when render output is authorized

Units: Blender internally uses Blender units; scene unit settings determine interpretation/display (commonly metric meters). Do not silently equate numeric values with millimeters.

## Capability map

| Capability | Native `bpy`/MCP | CU | Preferred | Evidence/status |
|---|---:|---:|---|---|
| Scene/object query | yes | limited | native | docs-only |
| Exact transforms/object creation | yes | imprecise | native | docs-only |
| Bulk scene edits/assets/materials | yes | no/fragile | native | docs-only |
| Render execution/output settings | yes | render UI | native mutation + CU/render verification | docs-only |
| Viewport visual truth | render/scene data only | yes | CU | CU primary for user-visible state |
| Add-on/preferences/splash dialogs | not reliably | yes | CU | docs-only |
| Sculpting/painting/interactive gestures | limited/operator-dependent | yes | CU/hybrid | validate narrowly |
| Save/pack/publish | yes but destructive | dialogs | case-by-case, explicit consent | high risk |

Explicit native cannot-do/not-proven:

- MCP server/add-on setup and exact tool surface have not been validated on this machine;
- socket bridges often execute arbitrary Python and have no authentication;
- `bpy` scene correctness does not prove visible viewport framing or absence of modal warnings;
- operator behavior depends on context; a Python call can fail because the wrong editor/area is active.

Explicit CU cannot-do/not-proven:

- cannot prove exact mesh/object/transform/material semantics from pixels;
- viewport UIA is unreliable for canvas content.

## Verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| Native create/move object | `bpy.data`/object transform query | CU exact-window screenshot | wrong scene/context, object hidden/off-camera, modal block |
| Native material/mesh edit | data API property/count query | CU viewport/render spot-check | semantic change invisible or wrong object |
| Native render | output file exists/nonzero plus scene settings | CU screenshot if claim is user-visible render/window | file render differs from visible viewport or render still running |
| CU viewport/dialog action | fresh CU screenshot/tree | native scene/object/render-state query | visual action did not alter scene or wrong object selected |

## Worked flow skeletons

1. **Object creation:** scratch scene -> native create cube/empty/mesh -> query `bpy.data.objects` count/name/transform -> CU screenshot shows object in exact Blender window/no modal.
2. **Camera/render validation:** native set camera/render path in owned scratch job -> render -> verify output file and scene camera settings -> CU verifies Blender is not stuck in a modal/render-error state.
3. **Context failure recovery:** `bpy.ops` fails because context is wrong -> use direct data API or query/change context deliberately; CU verifies no hidden modal.
4. **UI-only add-on action:** CU operates panel -> native reads the resulting object/scene property; if unchanged, stop and reconcile.

## Safety notes

- Socket MCP bridges and embedded Python are arbitrary code execution inside Blender. Keep sockets loopback and use only authorized sessions.
- Verify port ownership; another application-specific bridge may use the same default port.
- Rendering can consume significant CPU/GPU time; start only authorized scratch renders.
- Never overwrite user `.blend` files or render outputs without explicit approval.

## Validation status

Docs-only skeleton. No local Blender installation/add-on/socket was probed in this task. Before integration, validate: Blender version, MCP add-on installation state, socket ownership/port, read-only scene query, one scratch object mutation, and CU screenshot cross-check.

## Sources

- Blender MCP announcement: <https://www.blender.org/lab/mcp-server/>
- Blender Python API documentation: <https://docs.blender.org/api/current/>
- Reference Blender MCP implementation: <https://github.com/ahujasid/blender-mcp>
