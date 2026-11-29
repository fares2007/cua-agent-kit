---
name: hybrid-kicad
description: Use when operating KiCad through both cua-driver computer use and KiCad's native IPC API (`kicad-python`) or CLI. Covers running-session constraints, PCB/schematic coverage limits, board semantics, visual verification, and export safety.
metadata:
  app_id: kicad
  native_channel_type: ipc-api-and-cli
  validation: docs-only
  platforms: windows-macos-linux
---

# Hybrid KiCad

KiCad's modern native channel is the IPC API, with official Python bindings in `kicad-python`. It is not a standalone file-editing library: for KiCad 9/10 it communicates with a running KiCad GUI and has important coverage limits. Use it for exact board/project semantics; use CU for canvas truth, dialogs, preferences, and UI gaps. Use `kicad-cli` for supported noninteractive export/conversion tasks.

## Scope and ownership

KiCad projects often contain design history and generated outputs. Use scratch copies for automation experiments. Never overwrite PCB/schematic files, run destructive cleanup, alter libraries, or publish fabrication outputs without explicit confirmation.

## Channels

### CU channel: cua-driver

- Bind exact KiCad/PCB Editor/Schematic Editor `(pid, window_id)`.
- The design canvas is custom-rendered; use screenshots/`zoom` for visual evidence. Do not infer connectivity or design-rule truth from pixels.
- Preferences, plugin enablement, library warnings, save/recovery dialogs, and export dialogs are CU evidence.

### Native channel: KiCad IPC API / `kicad-python`

Facts from official KiCad documentation/package metadata:

- IPC API is available in KiCad 9.0+.
- KiCad must be running with the API server enabled in **Preferences > Plugins**.
- `kicad-python` communicates with a running KiCad instance; it is not a standalone library for manipulating KiCad files without KiCad running.
- KiCad 9/10 IPC API plugins are PCB Editor-only. KiCad 11 adds Schematic Editor plugin support.
- KiCad 9/10 IPC API has no plotting/export support; KiCad 11 adds export support. For earlier versions, use `kicad-cli` for supported exports.
- Legacy SWIG PCB bindings are deprecated in KiCad 9 and planned for removal in KiCad 11.
- `KiCad.check_version()` should be used because client/server versions can drift.

Connection shape (docs-only):

```python
from kicad import KiCad
kicad = KiCad()  # uses KICAD_API_SOCKET/default socket unless overridden
kicad.check_version()
```

`KICAD_API_SOCKET` and `KICAD_API_TOKEN` may be set when KiCad launches API plugins. Do not print tokens or treat them as secrets to harvest; use them only in-process when legitimately supplied by the plugin host.

### CLI channel

`kicad-cli` is the supported noninteractive route for many export/conversion jobs. It is separate from the IPC API. Validate exact subcommands against the installed version before use. CLI file output is semantic/file evidence, not visual UI proof.

## Capability map

| Capability | IPC/`kicad-python` | `kicad-cli` | CU | Preferred | Evidence/status |
|---|---:|---:|---:|---|---|
| Connect/query running KiCad | yes | no | no | native IPC | docs-only |
| PCB object/board semantic query | yes, coverage expanding | no | pixels/tree only | native IPC | docs-only |
| PCB edits/plugins | yes, KiCad 9+ | no | manual/canvas | native IPC + CU verification | docs-only |
| Schematic automation | limited by version; KiCad 11 adds plugin support | limited/version-dependent | yes | case-by-case | verify installed version |
| Plot/export fabrication outputs | no in KiCad 9/10; yes in 11+ | yes for supported jobs | export dialogs | CLI/native first, CU for dialog gaps | version-sensitive |
| Canvas visual truth | no | no | yes | CU | custom canvas |
| Preferences/plugin enablement | no/limited | no | yes | CU | user consent |
| DRC/ERC semantics | version/coverage-dependent | some CLI support | visible markers | native/CLI preferred when available | validate exact version |

Explicit native cannot-do/not-proven:

- cannot operate without KiCad running and API enabled (for GUI IPC mode);
- KiCad 9/10 cannot use IPC for schematic-editor plugins or plotting/export;
- API coverage is expanding and not necessarily equivalent to legacy SWIG or every GUI feature;
- version mismatch must be checked.

Explicit CU cannot-do/not-proven:

- cannot prove net connectivity, constraints, footprint identity, DRC status, or exact coordinates from pixels;
- accessibility trees may not expose canvas items.

## Verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| IPC PCB edit/plugin action | IPC object/board query | CU screenshot of exact PCB window/no modal | wrong board/session, async refresh, hidden dialog |
| CLI export | command exit + output file metadata/content | CU only if visible export/window claim is needed | wrong project/version/options/path |
| CU preferences/plugin enablement | fresh CU preferences state | IPC connection/version probe | setting did not take effect or wrong KiCad instance |
| CU canvas/manual edit | fresh CU screenshot/tree | IPC object/net/position query | visual gesture did not commit semantic board change |

## Worked flow skeletons

1. **Read-only IPC smoke:** user/integrator starts KiCad with API enabled -> connect -> `check_version()` -> query project/board identity -> CU verifies exact window/title. No mutation.
2. **PCB object edit:** scratch project -> baseline object/net/position through IPC -> one IPC mutation -> re-read semantic state -> CU screenshot shows expected canvas region/no modal.
3. **CLI fabrication/export:** copy/owned project -> run exact validated `kicad-cli` export -> verify exit status and output files -> use CU only for version-specific dialog gaps.
4. **Enable API:** CU opens Preferences > Plugins and observes state. If enabling changes user config, ask first. Afterward IPC connection probe verifies.

## Safety notes

- IPC clients act inside the running design session. Treat as privileged.
- Do not expose IPC sockets or print tokens/environment values.
- Fabrication outputs can be expensive/irreversible once shared; generating files locally still requires ownership/path care.
- Never batch-edit production boards without backups/scratch validation.

## Validation status

Docs-only skeleton. No KiCad installation or socket was probed. Integration validation: installed KiCad version, API enabled state, read-only connection/version check, one scratch PCB query/edit, one CLI export in a scratch copy, and CU cross-checks.

## Sources

- KiCad IPC API for add-on developers: <https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/>
- `kicad-python` package/docs: <https://pypi.org/project/kicad-python/> and <https://docs.kicad.org/kicad-python-main/>
- Legacy PCB Python bindings deprecation notice: <https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/>
