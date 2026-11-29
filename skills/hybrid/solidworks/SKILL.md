---
name: hybrid-solidworks
description: Use when operating SolidWorks through both cua-driver computer use and the native SolidWorks COM/API object model. Covers attach-first COM access, feature/dimension verification, dialogs, and safe CAD automation.
metadata:
  app_id: solidworks
  native_channel_type: com-api
  validation: static-machine-recon-only
  platforms: windows
---

# Hybrid SolidWorks

SolidWorks exposes a mature COM automation API. Use it for exact document, feature, dimension, mass, and export operations; use CU for dialogs, visual truth, graphics-area interaction, and operations the API does not expose or has not proven. This is a skeleton: object names and setup are grounded, but no live COM attach or app launch has been performed.

## Scope and ownership

Classify the document as `agent-owned-scratch`, `user-open-attached`, or `unknown` before mutation. SolidWorks documents are often production work. Never save over, close, delete, check in/out of PDM, publish, or change references without explicit confirmation.

## Channels

### CU channel: cua-driver

- Bind exact `SLDWORKS.exe` `(pid, window_id)` with `list_windows`.
- Use fresh `get_window_state` and `element_token` for ribbon/dialog controls.
- Treat the graphics area as custom-rendered pixels unless UIA proves otherwise.
- Expect modal warnings, rebuild errors, file-reference dialogs, license/activation surfaces, PDM prompts, and recovery dialogs. CU is the primary truth for these.

### Native channel: COM object model

Root ProgID: `SldWorks.Application`  
Observed CLSID on this machine: `{666aaee2-7a21-40fc-b768-2078840a88c3}`

Attach-first Python shape (requires `pywin32`, not installed in the tested environments here):

```python
import win32com.client
sw = win32com.client.GetActiveObject("SldWorks.Application")  # attach only; fails if not running
# Do not use Dispatch merely as a probe: it may start SolidWorks.
model = sw.ActiveDoc
```

Zero-extra-dependency PowerShell attach shape:

```powershell
$sw = [Runtime.InteropServices.Marshal]::GetActiveObject("SldWorks.Application")
$model = $sw.ActiveDoc
```

Creation shape (starts an instance; use only for owned scratch work):

```powershell
$sw = New-Object -ComObject "SldWorks.Application"
$sw.Visible = $true
```

Key object concepts from official SolidWorks API documentation:

- `ISldWorks` / application root: documents, frame, commands, visible state.
- `IModelDoc2`: active part/assembly/drawing document.
- `IFeatureManager` / `IFeature`: feature tree creation and inspection.
- `IDimension`: dimension values. `GetSystemValue3` returns SI units (length in meters, angles in radians) independent of document units; use it for machine reasoning.
- `IMassProperty` / mass-property methods: volume, mass, center of mass when available for the document type.
- `IModelDocExtension`, selection, export, and configuration objects for specialized operations.

Document type constants commonly used by examples: part `1`, assembly `2`, drawing `3`. Confirm constants from the installed type library before shipping code.

## Local machine findings (2026-11-29)

Verified statically:

- `C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\SLDWORKS.exe` exists.
- `sldworks.tlb` and `SolidWorks.Interop.sldworks.dll` exist in the installation.
- Registry ProgID `SldWorks.Application` exists and points to the CLSID above.
- No live COM attach/create probe was run because that could start or affect SolidWorks.
- `pywin32` was absent from the Python environments tested, so Python COM examples are docs-ready but not executable here without an isolated dependency environment.
- SolidWorks was not launched.

Do not claim the API works on this machine until an integration run performs an attach/read-only smoke test with authorization.

## Capability map

| Capability | Native COM/API | CU | Preferred | Evidence/status |
|---|---:|---:|---|---|
| Attach to running app/document | yes | no | native | registry/type library verified; live untested |
| Inspect active document/type/title/path | yes | window title only | native | official docs; live untested |
| Feature tree inspection | yes | visual tree | native | official docs; live untested |
| Dimension read/write | yes | dialog/manual | native | official docs; units SI via `GetSystemValue3` |
| Rebuild state/errors | partially, API-dependent | dialogs/warnings | hybrid | must validate exact members |
| Mass/volume properties | yes | measure UI | native | official docs; live untested |
| Create/edit sketches/features | yes | possible manually | native | broad API, recipes docs-only |
| Export/save | yes | save/export dialogs | native for exact output; CU for dialog-only prompts | high risk; user authorization required |
| Visual graphics truth | limited/screenshot methods may exist but unproven | yes | CU | CU is primary |
| Dialog/license/PDM/recovery handling | not reliably | yes | CU | user consent; never bypass licensing/PDM policy |
| Interactive selection/gestures | API selection exists but complex | yes | case-by-case | validate per task |

Explicit native cannot-do/not-proven:

- cannot prove what the user-visible viewport looks like;
- not every interactive command/dialog is guaranteed to have a direct API equivalent;
- PDM, licensing, activation, cloud/3DExperience, and account surfaces are user-consent territory;
- exact feature creation recipes are not live-validated here.

Explicit CU cannot-do/not-proven:

- cannot prove exact feature type, dimensions in meters/radians, mass, or model identity;
- pixel/screenshot recognition is not semantic CAD truth.

## Verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| COM dimension edit | re-read `GetSystemValue3`/document state | CU viewport/feature tree/no error dialog | wrong dimension/config, failed rebuild, dialog block |
| COM feature operation | feature tree/query/count | CU visible model/tree spot-check | partial failure or wrong document |
| COM export/save (authorized) | API/file result | filesystem evidence; CU only if dialog proof matters | destination/path/permission/dialog issue |
| CU warning/error dismissal | fresh CU state shows dialog gone | COM query target feature/rebuild/document state | dialog closed without operation completing |
| CU manual GUI edit | fresh CU state/screenshot | COM dimension/feature/mass query | visual action did not commit semantic model change |

## Worked flow skeletons

1. **Read-only attach smoke:** user has SolidWorks open; attach with `GetActiveObject`; read application visible state, active document title/type/path; CU verifies same exact window/title. No mutation.
2. **Dimension edit:** baseline dimension system value -> set through approved API member -> rebuild if required -> read system value -> CU screenshot/tree shows no error and visible model updated.
3. **Mass validation:** after native or CU model edit, COM reads mass/volume; CU proves no warning dialog and visible viewport shows expected geometry. Native numbers are semantic proof, pixels are presentation proof.
4. **Dialog recovery:** native operation stalls/fails -> CU inspects modal -> ordinary error is reported exactly; consent/license/PDM prompt stops for user -> after authorized dismissal, COM verifies whether state changed.
5. **Owned scratch export:** create owned instance/document only when explicitly authorized -> export through API -> verify file exists/nonzero/hash if needed -> close only the owned instance.

## Safety notes

- Attach-first for user-open work; start only owned scratch instances.
- COM automation can mutate production models and consume licenses. State ownership.
- PowerShell COM avoids Python dependencies but is still full automation privilege.
- Do not bypass activation, licensing, PDM permissions, sign-in, or user warnings.
- Keep units explicit: COM system values are SI (meters/radians), while user-facing documents often display millimeters/degrees.

## Validation status

- Verified statically: installation, type library/interop assembly, registry ProgID/CLSID.
- Verified live: none.
- Assumed from vendor documentation: object model entries and unit behavior.
- Pending integration validation: read-only attach, active document identity, dimension read, one scratch mutation with cross-verification.

## Sources

- SolidWorks API Help landing/object model documentation: <https://help.solidworks.com/2026/english/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.ISldWorks.html>
- SolidWorks `IDimension.GetSystemValue3`: <https://help.solidworks.com/2026/english/api/sldworksapi/SOLIDWORKS.Interop.sldworks~SOLIDWORKS.Interop.sldworks.IDimension~GetSystemValue3.html>
- SolidWorks API fundamentals/training material: <https://www.solidworks.com/sites/default/files/api_fundamentals_training_course.pdf>
- Local evidence: `C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS` installation and HKCR `SldWorks.Application` registry entries.
