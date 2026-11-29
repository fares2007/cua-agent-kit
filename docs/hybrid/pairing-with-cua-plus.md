# Pairing hybrid skills with cua+ / cua-agent-kit

Purpose: make the pairing automatic enough that an agent does not treat cua-driver as the only way to operate an application. The hybrid skills are deliberately subordinate to cua-driver's safety rules; they add native-channel knowledge, verification pairs, and per-app gaps.

## 1. What the main `cua-computer-use` skill should reference

The main skill already says to prefer APIs, CLIs, and files when they can do the task. Add a short routing section, not a duplicate of every app skill:

```markdown
## Hybrid application routes

Before driving a complex application with GUI input, check whether a `hybrid-*` skill exists for it. If it does, read that skill before mutating the app. Hybrid skills pair this computer-use channel with the application's native API/MCP/COM/IPC channel and define:

- which operations belong on which channel;
- the required opposite-channel verification after every mutation;
- known capability gaps and recovery recipes;
- app-specific safety and ownership rules.

Use pure computer use when no hybrid skill exists, the native channel is absent/broken, or the requested outcome is itself visual/GUI behavior. State reduced confidence when no semantic verification channel is available.
```

The main skill should **not** hard-code application setup. Per-app skills own that. The main skill owns generic CU discipline: exact windows, fresh tokens, background-first delivery, screenshots as evidence, refusal handling.

## 2. How cua-agent-kit should surface the skills

Recommended layout after the orchestrator merges this staging tree:

```text
skills/
  cua-computer-use/SKILL.md          # generic CU skill; links to hybrid routing
  hybrid/
    fusion360/SKILL.md
    solidworks/SKILL.md
    blender/SKILL.md
    chromium-browser/SKILL.md
    kicad/SKILL.md
    excel/SKILL.md
docs/
  hybrid/methodology.md
  hybrid/skill-template.md
  hybrid/pairing-with-cua-plus.md
```

Agent-facing behavior:

1. **Task mentions an app** matching `metadata.app_id` or aliases -> load `skills/hybrid/<app>/SKILL.md` before mutation.
2. **Generic GUI task** -> use `cua-computer-use` normally.
3. **Hybrid skill present but native channel unavailable** -> continue only in the mode the skill permits; mark the run `CU-only` and do not claim semantic verification.
4. **No hybrid skill** -> runtime discovery may still find an MCP/API. If the agent uses it, follow `docs/hybrid/methodology.md` even without a per-app skill.

A small index in the kit's installer or manifest is enough:

```json
{
  "hybrid_skills": [
    {"app_id":"fusion360","aliases":["fusion","autodesk fusion","fusion 360"],"skill":"skills/hybrid/fusion360/SKILL.md"},
    {"app_id":"solidworks","aliases":["solidworks","sldworks"],"skill":"skills/hybrid/solidworks/SKILL.md"},
    {"app_id":"blender","aliases":["blender"],"skill":"skills/hybrid/blender/SKILL.md"},
    {"app_id":"chromium-browser","aliases":["chrome","edge","brave","chromium"],"skill":"skills/hybrid/chromium-browser/SKILL.md"},
    {"app_id":"kicad","aliases":["kicad","pcbnew"],"skill":"skills/hybrid/kicad/SKILL.md"},
    {"app_id":"excel","aliases":["microsoft excel","excel"],"skill":"skills/hybrid/excel/SKILL.md"}
  ]
}
```

## 3. Install-time detection principles

Detection is **not** launching the application and **not** editing user agent configuration without consent. An installer should produce a report with four states:

- `native-ready`: app and native bridge both detected;
- `native-needs-setup`: app detected, bridge missing/broken;
- `cu-only`: app detected but no native channel detected;
- `not-detected`: app not found.

The detection pass may inspect files, registry entries, package metadata, configured MCP server names, and version commands that are documented as non-launching. It must not use COM `Dispatch`/`New-Object`, start MCP servers that have side effects, open documents, sign in, or probe authenticated browser profiles.

### Install-time detection table

| App | App installation evidence | Native channel evidence | Non-launching health evidence | Default installer recommendation |
|---|---|---|---|---|
| Fusion 360 | `%LOCALAPPDATA%\Autodesk\webdeploy\production\*\Fusion360.exe`; `%APPDATA%\Autodesk\Autodesk Fusion 360\API\Python\defs\adsk` | `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\Fusion360MCP\Fusion360MCP.manifest`; MCP client entry for `fusion360`; PyPI package `fusion360-mcp-server` | Parse manifest; inspect MCP client config/logs read-only; do not require Fusion to run. On this machine the PyPI server needs an `mcp<2` constraint until a fixed release is published. | Install hybrid skill; report add-in `runOnStartup:false`; tell user/integration to start add-in in Fusion during live validation |
| SolidWorks | `C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\SLDWORKS.exe`; `sldworks.tlb`; `SolidWorks.Interop.sldworks.dll`; HKCR `SldWorks.Application` | COM ProgID registration and type library presence | Registry/file checks only. Do not `Dispatch` or `New-Object` during detection because they may start SolidWorks. | Install hybrid skill; use PowerShell COM for zero-dependency attach, Python/`pywin32` when explicitly installed |
| Blender | Blender executable/installation or Steam/scoop/path entry | Blender Python API is built in; MCP requires the separate Blender MCP add-on/server | `blender --version` only if documented non-launching; inspect add-on presence/config | Install skill as docs-only until a live Blender session validates add-on/socket |
| Chromium-family browser | Chrome/Edge/Brave executable registration/install path | cua-driver browser tools; optionally Chrome DevTools for agents/Puppeteer/ChromeDriver | Browser version command or cua-driver bind state; never attach to authenticated existing profile as a probe | Use cua-driver typed browser tools first; raw CDP only for owned/isolated/authorized targets |
| KiCad | `kicad.exe`/`kicad-cli` installation, versioned KiCad data paths | KiCad 9+ IPC API enabled in Preferences > Plugins; `kicad-python` package | `kicad-cli version` or file/package presence; socket/env presence only when user has KiCad running | Install skill; mark IPC unavailable until enabled and live-validated |
| Excel | Office/Excel executable or HKCR `Excel.Application`; Office interop metadata | COM object model | Registry/file checks only; do not start Excel as a probe | Install skill; attach to user-authorized running workbook or create owned scratch instance in integration |

This table is a starting point, not a claim that all paths exist on every machine.

## 4. Runtime detection algorithm for agents

At run time the agent should use the install report plus live evidence:

1. Match app alias -> load hybrid skill.
2. Read-only inventory: exact windows through `list_windows`; native health through already-configured MCP `ping`, COM attach-only probe, IPC environment/socket metadata, or CLI version as appropriate.
3. Classify mode: `full-hybrid`, `native-only`, `cu-only`, or `blocked`.
4. Bind exact identities: `(pid, window_id)` plus native document/project/page object.
5. Before first mutation, state ownership and verification pair.
6. After mutation, execute the pair and report both pieces of evidence.

Do not launch a heavy application solely to improve the inventory. If the task requires it, launch deliberately through cua-driver/native documented means and record ownership (`agent-started`) versus attachment (`user-open-attached`).

## 5. Installer/config-change policy

The kit installer may:

- copy skills into the agent's skill directory;
- print or write a report describing missing native bridges;
- optionally generate a *proposed* MCP config fragment.

The installer must not silently:

- edit `.claude.json`, Claude Desktop config, Cursor config, Devin/Windsurf config, or other real agent config;
- install Python packages globally;
- copy add-ins into a CAD application;
- enable browser remote debugging or attach to authenticated profiles;
- launch Fusion, SolidWorks, Excel, Blender, or KiCad.

Any config change should be an explicit integration step with a diff, backup, rollback, and user consent.

## 6. Fusion 360 special case from this machine

The Fusion pairing is high-value but currently not live-ready without integration work:

- The configured MCP command is present in Claude-related config, but the server exits during initialization because published `fusion360-mcp-server 0.1.0` accepts unbounded `mcp>=1.0`; the resolved environment used MCP Python SDK `2.3.0`, whose low-level server no longer has v1 decorator registration. The observed error is exactly `AttributeError: 'Server' object has no attribute 'list_tools'`.
- The local add-in is installed but `runOnStartup:false`, so Fusion must be running and the add-in must be started before socket commands work.
- The correct immediate client-side workaround to propose (not apply silently) is to constrain the MCP Python SDK below 2 in the `uvx` invocation, for example `uvx --with "mcp==1.30.0" fusion360-mcp-server --mode socket`. This command shape is validated against local `uvx --help`; dependency resolution and server startup remain pending integration validation because running `uvx` would mutate caches outside this staging task.
- The upstream repository's current `pyproject.toml` already shows `mcp>=1.0,<2`, but PyPI 0.1.0 metadata still shows `mcp>=1.0`; integration should verify whether a new release exists before hard-coding a workaround.

## 7. Acceptance criteria for integration

The pairing is correctly wired when:

1. an agent asking to operate Fusion/SolidWorks/Blender/KiCad/Excel/browser automatically sees the matching hybrid skill;
2. the skill selection is visible in run notes;
3. the runtime mode is one of `full-hybrid`, `native-only`, `cu-only`, or `blocked`;
4. a mutation report always names same-channel readback and opposite-channel verification;
5. installer detection makes no heavy launches and no silent config edits;
6. broken native channels produce explicit degradation, not invisible pure-GUI automation.
