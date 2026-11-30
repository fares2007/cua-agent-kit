---
name: hybrid-fusion360
description: Use when operating Autodesk Fusion (Fusion 360) through both cua-driver computer use and the Fusion MCP/native Python API channel. Covers the local MCP-to-add-in bridge, object model, cross-verification, recovery, and safe CAD automation.
metadata:
  app_id: fusion360
  native_channel_type: mcp-to-tcp-addin-python-api
  validation: partial-live-cu-only
  platforms: windows
---

# Hybrid Fusion 360

Fusion is the flagship hybrid case: a rich CAD object model is reachable through an MCP server, while the GUI/viewport remains necessary for visual truth, dialogs, cloud/account surfaces, and unexposed UI behavior. Use native first for precise model operations; use CU to prove what the user sees.

## 1. Scope and ownership

Use only for Autodesk Fusion desktop. Before mutating, classify the design as:

- `agent-owned-scratch` — created by this run; preferred;
- `user-open-attached` — explicit authorization to attach; read before writing;
- `unknown` — stop.

Never save over, close, delete, share, publish, export to a destination the user did not choose, or sign/account/cloud-sync mutate without explicit confirmation. Fusion documents may be cloud-backed even when the visible operation looks local.

## 2. Channels

### CU channel: cua-driver

1. `list_windows` and bind exact `(pid, window_id)` for Fusion.
2. `get_window_state` with a narrow query; use fresh `element_token` (`<snapshot_id>:<row>`). The graphics viewport is custom-rendered: treat it as pixels unless a fresh UIA row proves otherwise.
3. Use `click`, `type_text`, `set_value`, `hotkey`, `press_key`, `scroll`, `zoom`, or `run_steps`; default `delivery_mode:"background"`. Foreground/desktop is an authorized escalation.
4. Verify at checkpoints with fresh state/screenshot. `verify_state` `unknown` means unknown.

Fusion CU notes (live-observed on Windows, Qt 6.8 `Qt683QWindowIcon`):

- Expected process/window: `Fusion360.exe`, title usually contains `Autodesk Fusion` and the active design or `Home`. Exact names are machine/version dependent.
- Home tab (`Fusion Home Tab (HomeTab)` WebView) exposes rich UIA for Recent project cards (`Custom` with `invoke` + `Text "<design name>"`), search box, and action buttons.
- Top document tabs (`QTABTabBar-0`) and the Quick Access Toolbar (`QATToolBar-0` / `ToolbarFramework::QTView`) are custom-painted Qt containers without child UIA buttons for File, Home, Data Panel, Save, or document tabs.
- Background pixel clicks (`delivery_mode:"background"`) switch open document tabs cleanly without stealing focus.
- Toggling the Data Panel shifts top-bar icons horizontally (~480px at 1568px scaled width); always take a fresh screenshot before computing pixel coordinates.
- `QATToolBar-0` File dropdown menu ignores background `PostMessage` and auto-dismisses on single-call `delivery_mode:"foreground"` focus restore (`WM_ACTIVATE(WA_INACTIVE)`). Avoid GUI File -> Export menu loops for batch exports; prefer the native Fusion Python API (`ExportManager`) or an authorized Fusion add-in.
- Browser tree and ribbon often have useful UIA; canvas geometry does not. Do not infer bodies/features from pixels alone.
- Startup, sign-in, update, cloud sync, recovery, licensing, or document migration dialogs may block the model. CU is often the only proof such a dialog exists.

### Native channel: Fusion MCP server -> TCP add-in -> Fusion Python API

Architecture:

```text
agent/MCP client
  -> stdio: fusion360-mcp-server (Python package)
  -> newline-delimited JSON over TCP localhost:9876
  -> Fusion360MCP add-in socket server
  -> EventBridge / adsk.core.CustomEvent
  -> Fusion API on Fusion's main thread
```

Important behavior:

- `ping` is a fast path in the add-in and does not exercise the Fusion API. A successful ping proves socket connectivity, not model access.
- Mutations are queued onto Fusion's main thread; Fusion threading rules still apply.
- Commands are documented to time out around 30 seconds. The upstream README warns that batching multiple operations in one call can crash the add-in. Prefer one semantic operation per MCP call; use a deliberately small `execute_code` transaction only when the package exposes no suitable operation and the code is short.
- The socket server has no authentication. Keep it on loopback (`127.0.0.1`/`localhost`); do not expose it to a LAN. `execute_code` is arbitrary Python inside Fusion.
- Add-in host/port can be changed with `FUSION_MCP_HOST`/`FUSION_MCP_PORT`; default port is 9876.
- Error envelopes can be nested: outer transport may say `status:"success"` while `result.ok:false` carries `error_kind`, `error_message`, hints, and traceback. The published cached 0.1.0 server only marks top-level `status == "error"` or a top-level `error` key as MCP `isError`, so a nested application failure may be displayed as `OK`. Upstream `main` has improved structured error mapping, but that improvement is not proof of what the locally resolved package does. Always inspect `ok`/error fields explicitly; do not rely only on MCP `isError`.
- Some mutation commands return before/after `deltas` for counts/mass/bounds. Treat deltas as useful native evidence, not visual proof.

## 3. Reference-machine reconnaissance findings (2026-11-29)

These paths and MCP config observations are from a specific reference machine (do not assume `Fusion360MCP` or `uvx` is installed on every host — verify locally first):

- Fusion executable exists at `%LOCALAPPDATA%\Autodesk\webdeploy\production\39e8a3d5e919c70b05ef3ebfe9c6bfc8d9ee001e\Fusion360.exe`.
- API stubs exist under `%APPDATA%\Autodesk\Autodesk Fusion 360\API\Python\defs\adsk` (`core.py`, `fusion.py`). They confirm the object paths used below.
- Add-in exists at `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\Fusion360MCP`.
- Add-in manifest parses as JSON: id `6b98393d-7998-4d19-a8e5-c8b5e3d7f4a2`, version `0.1.0`, `runOnStartup:false`, supported OS `windows|mac`. Therefore Fusion must be running and the add-in must be started manually unless integration changes it.
- All 8 installed add-in Python files compile in memory; no syntax errors.
- Known Claude Desktop config uses `%LOCALAPPDATA%\hermes\bin\uvx.exe` with args `fusion360-mcp-server --mode socket`. Do not edit that file from this skill.
- Logs from Claude MCP show the published server crashing during startup at `fusion360_mcp/server.py` with exactly: `AttributeError: 'Server' object has no attribute 'list_tools'`.
- Cause: PyPI `fusion360-mcp-server 0.1.0` metadata requires `mcp>=1.0` with no upper bound. The resolved cached environment had MCP Python SDK `2.3.0`, whose low-level `Server` no longer provides the v1 decorator registration API. Latest MCP 1.x at research time was `1.30.0`; latest overall was `2.3.0`.
- Upstream repository `pyproject.toml` now shows `mcp>=1.0,<2`, but PyPI 0.1.0 metadata still showed unbounded `mcp>=1.0`. Verify whether a fixed release exists before hard-coding a workaround.
- A plausible immediate client-side workaround is `uvx --with "mcp==1.30.0" fusion360-mcp-server --mode socket`. `uvx --with` syntax was verified against local `uvx 0.12.15`; dependency resolution and actual server startup are **pending integration validation** because running it would mutate caches outside this staging task.
- Devin/Windsurf logs also show a `fusion360` stdio server repeatedly starting, failing a discover probe, and dying with `connection closed: initialize response`, but the exact originating Devin config entry was not found in the config-like files inspected. Treat that as an observed symptom, not a fully explained config chain.
- Command-surface version mismatch is concrete: local add-in dispatch has 89 command names; the locally cached MCP package exposes 80 tools; upstream `main` exposes 93. The add-in commands not exposed by the cached MCP package are exactly `create_box_parametric`, `export`, `export_view_sheet`, `get_bounding_box`, `get_design_type`, `import_mesh`, `rename_body`, `render_view`, and `set_design_type`. No cached MCP tools were missing from the local add-in dispatch. Verify package/add-in pairing before relying on any command, especially `render_view` or generic `export`.

Live validation **not yet done**: Fusion was not launched, `localhost:9876` was not probed, no add-in log was found (`~/fusion360mcp.log` absent), and no MCP command completed on this machine.

## 4. Fusion API object map and units

Primary references:

- Autodesk Fusion 360 API Reference Manual: <https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-7B5A90C8-E94C-48DA-B16B-430729B734DC>
- Autodesk API user's manual/manuals landing pages: <https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-C1545D80-D804-4CF4-899D-6AF54A6B4593>
- Autodesk object-model diagram: <https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-88a7d1ec-5eed-4961-9287-061b8b59601a>

Core entry points:

```python
import adsk.core, adsk.fusion
app = adsk.core.Application.get()
ui = app.userInterface
design = adsk.fusion.Design.cast(app.activeProduct)
root = design.rootComponent
```

Useful object paths verified in local stubs:

| Goal | Object path / method |
|---|---|
| Active document/product | `app.activeDocument`, `app.activeProduct`; cast product to `adsk.fusion.Design` |
| Design type/timeline | `design.designType`, `design.timeline` |
| Root component | `design.rootComponent` |
| Sketches | `root.sketches`, `root.sketches.add(planarEntity)`, `sketch.sketchCurves.sketchLines` |
| Rectangle | `sketchLines.addTwoPointRectangle(pointOne, pointTwo)` |
| Features | `root.features`, `root.features.extrudeFeatures` |
| Extrude | `extrudeFeatures.createInput(...)` / `.add(...)` or `.addSimple(profile, distance, operation)` |
| Bodies | `root.bRepBodies`, `root.bRepBodies.itemByName(name)` |
| User parameters | `design.userParameters`, `.itemByName(name)`, `.add(name, valueInput, units, comment)` |
| Parameter edit | `parameter.expression` (unit-aware string) or `parameter.value` (database units) |
| Timeline | `design.timeline`, `.moveToEnd()`, timeline items in creation order |
| Viewport | `app.activeViewport`; `Viewport.saveAsImageFile(filename, width, height)` exists in stubs and re-renders image output |
| Camera/view fit | `activeViewport.camera`, `.fit()`, `.refresh()` where exposed |

Units are a major failure mode:

- Fusion database length units are **centimeters** and angles are **radians**.
- `ValueInput.createByReal(5)` with a length parameter means 5 cm, not 5 mm.
- Prefer expressions with explicit units (`"50 mm"`, `"30 deg"`) when setting `parameter.expression`.
- The MCP package documentation also says its command units are centimeters; do not mix MCP centimeters with user-facing millimeters.

## 5. Capability map

| Capability | Native MCP/API | CU | Preferred | Evidence/status |
|---|---:|---:|---|---|
| Ping bridge | yes (`ping`) | no | native | add-in source verified; live socket untested |
| Inspect scene/design | yes (`get_scene_info`, queries/execute code) | window/tree only | native | MCP package docs + source; live untested |
| Create/edit sketches | yes | possible but imprecise | native | package advertises sketch tools; live untested |
| Constraints/dimensions | yes | possible in dialogs | native | package advertises tools; live untested |
| Extrude/revolve/features | yes | possible manually | native | package advertises tools; live untested |
| Bodies/primitives | yes | limited precision | native | package advertises tools; live untested |
| Parameters | yes | parameters dialog | native | package advertises; API stubs confirm |
| Assembly/joints | yes | dialogs/manual | native | package advertises; live untested |
| Inspection/measure/mass | yes | visible measure UI | native | package advertises; API object model supports |
| Appearance/material | yes | visible feedback | native mutation + CU verification | package advertises; live untested |
| Export | yes | export dialogs | native for exact format/path, CU for dialog-only options | package advertises; cloud/destination caution |
| CAM | advertised | heavily dialog-driven | case-by-case | docs-only, high risk; validate narrowly |
| Arbitrary API code | yes (`execute_code`) | no | native only for small owned transactions | powerful/dangerous; source verified |
| Visual viewport truth | limited (`render_view` if exposed) | yes | CU | add-in command mismatch; CU is primary |
| Cloud/data panel/share/account/update | not proven | yes | CU with explicit consent | treat native as absent until proven |
| Fusion preferences/add-in manager/licensing | not proven | yes | CU | do not bypass user/licensing controls |

Explicit native cannot-do/not-proven:

- no live proof any MCP command works on this machine yet;
- published server startup is currently broken with MCP SDK 2.3.0;
- cloud/account/data-panel actions are not safely assumed to be covered;
- package/add-in command mismatch means `get_design_type`, `set_design_type`, `render_view` are not guaranteed;
- broad advertised CAM coverage is unvalidated and should not be treated as production-ready.

Explicit CU cannot-do/not-proven:

- cannot prove exact dimensions, parameters, body count, mass, or feature type from pixels;
- UIA may not expose custom viewport geometry;
- screenshots can lie through occlusion, stale graphics, wrong active document, or clipping.

## 6. Required verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | If they disagree |
|---|---|---|---|
| Native create/edit model | query body/sketch/feature/parameter counts and exact values; inspect `ok` and deltas | CU screenshot/state of exact Fusion window, no modal error | check active design, units, visibility, camera, dialogs, asynchronous rebuild |
| Native parameter change | read parameter expression/value and dependent feature state | CU visible viewport or Parameters dialog if open | cm/mm/radian mismatch, wrong parameter, wrong document |
| Native export | export result/path/status | filesystem evidence plus CU only if visible export UI matters | destination/cloud permission/path mismatch |
| CU dialog dismissal/confirmation | fresh CU state shows dialog gone | native query that original operation/state changed | dialog closed without committing; secondary modal; wrong design |
| CU manual viewport/edit gesture | fresh screenshot/tree | native object/parameter query | visual-only change or wrong entity; do not infer model success |
| Native render capture | image file exists and dimensions nonzero | CU screenshot for user-visible state if making visual claim | offscreen render can differ from user's viewport |

Disagreement is a stop condition. Refresh once, check identity/units/modal blockage/async rebuild, then report conflict rather than clicking repeatedly.

## 7. Runtime preflight recipe

Use this before any mutation:

1. CU: `list_windows`; identify exact Fusion `(pid, window_id)` if Fusion is already open. Do not launch Fusion merely to probe.
2. Native MCP health: if server is already configured/connected, call its smallest status/ping tool. Remember: ping proves socket, not Fusion API.
3. Native identity: read active design/document name/type, design type, root component name, body/sketch counts.
4. Ownership: classify design as agent-owned/user-open/unknown.
5. Bind evidence in run notes: `(pid, window_id)`, native document identity, ownership, mode.
6. If MCP server is absent or fails initialization, do not silently edit agent config. Continue CU-only only for visual/UI tasks or report `blocked` for precision CAD mutation.

## 8. Worked task flows

These are executable shapes, but live validation is pending. Inspect actual MCP tool schemas before use because names/arguments can change.

### Flow A — create an agent-owned parametric box through native API, verify visually

1. Create/open an agent-owned scratch design. If Fusion is not already running and the task did not authorize launch, stop.
2. Native baseline: active design name, body count, sketch count, user parameter count.
3. Native mutation, either through high-level MCP sketch/extrude tools or a small `execute_code` transaction shaped like:

```python
import adsk.core, adsk.fusion
app = adsk.core.Application.get()
design = adsk.fusion.Design.cast(app.activeProduct)
root = design.rootComponent
# Fusion internal length unit is centimeter: 5 x 3 x 2 cm = 50 x 30 x 20 mm.
sketch = root.sketches.add(root.xYConstructionPlane)
sketch.name = 'W6_BoxSketch'
sketch.sketchCurves.sketchLines.addTwoPointRectangle(
    adsk.core.Point3D.create(0, 0, 0),
    adsk.core.Point3D.create(5, 3, 0),
)
profile = sketch.profiles.item(0)
extrude = root.features.extrudeFeatures.addSimple(
    profile,
    adsk.core.ValueInput.createByReal(2),
    adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
)
extrude.name = 'W6_BoxExtrude'
```

4. Same-channel readback: body count increased by one; `root.bRepBodies` contains expected body; timeline includes sketch/extrude; inspect `ok` and error envelope.
5. Opposite-channel verification: exact Fusion window screenshot shows a solid and no modal error. Use native camera fit if exposed; do not use a render file alone as proof of what the user sees.
6. Final claim example: "Created `W6_BoxExtrude` in agent-owned design `<name>`; native readback showed body count 1; the exact Fusion window screenshot showed a visible solid and no modal error."

### Flow B — set a user parameter in millimeters without a unit mistake

1. Native baseline: `design.userParameters.itemByName('Length')` or create it in scratch design.
2. Prefer expression with explicit unit: `parameter.expression = '50 mm'` rather than setting raw centimeter value.
3. Same-channel readback: expression is `50 mm`; database value is expected in cm (`5.0`).
4. Native dependent check: bounding box/mass/dimension moved as expected.
5. CU verification: visible model/viewport or Parameters dialog shows expected value; no error dialog.
6. If native reads cm but user expects mm, convert at the boundary and state both units.

### Flow C — native operation blocked by a dialog

1. Native mutation returns success/failure or times out.
2. Native state may not change. Do not retry immediately.
3. CU `get_window_state` on exact window: inspect modal text, buttons, and whether Fusion is frontmost.
4. If the dialog is a user-consent/licensing/update/share prompt, stop and ask. If it is an ordinary task-relevant error, report exact text.
5. After authorized dismissal, query native state again. Closing a dialog is not proof the model operation succeeded.

### Flow D — use CU for a UI-only operation, native for semantic proof

1. Identify a genuine UI-only need (for example a vendor dialog or unproven workspace command). Record it as a native capability gap.
2. Native baseline: exact parameter/feature/document state expected to change.
3. CU: fresh state -> act with fresh element tokens; batch only short deterministic steps with `run_steps` + end observation.
4. CU readback: control/dialog state changed.
5. Native verification: query the semantic target. If it did not change, do not assume the click missed; inspect async rebuild, wrong active design, or second modal.

### Flow E — capture visual evidence

1. Native `execute_code` may use `app.activeViewport.saveAsImageFile(path, width, height)` if the environment permits file output. This gives a re-rendered viewport image independent of screen scaling.
2. CU screenshot answers a different question: what the user can actually see now, including clipping, occlusion, dialogs, and window state.
3. For full-hybrid visual claims, use both only when needed; for most tasks a CU screenshot of the exact window is the opposite-channel evidence.

### Flow F — broken MCP server recovery

1. If the `fusion360` MCP server does not appear or initialize, classify native as `broken`, not absent.
2. Read-only evidence to gather: configured command/args, client MCP log tail, package versions if already cached. Do not print secrets or edit config.
3. Known likely cause on this machine: MCP SDK 2.x incompatibility. Proposed fix: constrain `mcp<2` (for example `mcp==1.30.0`) or install a fixed `fusion360-mcp-server` release if one exists.
4. Integration validation must run the proposed server in a test environment and then validate with Fusion running and add-in started. Until then, all native Fusion recipes remain `docs/static-only`.

### Flow G — Batch export `.f3d` archives via native Fusion API

Prefer the Fusion API (`adsk.fusion.ExportManager`) over GUI `File -> Export` dialogs when exporting one or more designs to `.f3d` archives (after confirming the destination folder with the user):

```python
import adsk.core, adsk.fusion

app = adsk.core.Application.get()
design = adsk.fusion.Design.cast(app.activeProduct)
export_mgr = design.exportManager
opts = export_mgr.createFusionArchiveExportOptions(r"C:\path\to\output\design.f3d")
ok = export_mgr.execute(opts)
```

Cross-verification:
1. Same-channel readback: `execute(opts)` returns `True` (and `app.activeDocument.name` matches the intended design).
2. Opposite-channel verification: filesystem check confirms `<name>.f3d` exists with nonzero byte size, and `cua-driver` `get_window_state` on the Fusion window shows no modal error or cloud-export dialog.

## 9. Safety notes

- `execute_code` is full in-app Python execution. Use it only in authorized sessions and keep code small enough to reason about.
- The localhost socket has no authentication. Keep it loopback and treat every exposed command as privileged.
- Fusion cloud documents, sharing, versioning, and account state can have effects outside the local machine. Ask before save/share/delete/export destination changes.
- Do not batch a long multi-feature construction into one opaque command. One operation per call is slower but recoverable and matches the package warning.
- Do not run a second controlling process against the same Fusion session.

## 10. Validation status

Verified statically on this machine:

- Fusion executable/API stubs/add-in files exist.
- Add-in manifest parses; `runOnStartup:false`.
- 8/8 add-in Python files compile in memory.
- Cached MCP package Python files compile in memory.
- Published dependency conflict and exact startup exception identified from logs/package metadata.

Assumed from documentation but not live-validated here:

- MCP tool list, command behavior, before/after deltas, TCP JSON protocol behavior in a live Fusion session.
- Fusion API object behavior in a running application.
- `render_view`/design-type command availability through the MCP surface.

Pending integration validation:

1. choose fixed dependency release or apply `mcp==1.30.0` workaround;
2. launch/attach Fusion deliberately with user/integrator consent;
3. start the `Fusion360MCP` add-in;
4. `ping` bridge;
5. read scene on a scratch design;
6. create a small box;
7. verify native body count plus CU screenshot;
8. test one parameter unit conversion;
9. test error-envelope behavior with one deliberately invalid operation in scratch;
10. only then mark this skill `partial-live` or `live-validated`.

## 11. Sources

- Fusion 360 API Reference Manual: <https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-7B5A90C8-E94C-48DA-B16B-430729B734DC>
- Fusion 360 API object model diagram: <https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-88a7d1ec-5eed-4961-9287-061b8b59601a>
- faust-machines/fusion360-mcp-server repository: <https://github.com/faust-machines/fusion360-mcp-server>
- Local inspected files: `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\Fusion360MCP`, `%APPDATA%\Autodesk\Autodesk Fusion 360\API\Python\defs\adsk`, `%LOCALAPPDATA%\hermes\bin\uvx.exe`
