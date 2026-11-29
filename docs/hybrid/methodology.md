# Hybrid computer-use/native-channel methodology

Status: draft for integration into `cua-agent-kit`. Written against the documented cua-driver surface on 2026-11-29. It is a methodology, not a claim that every recipe has been run.

## 1. The two-channel model

A hybrid application skill drives one application through two independent channels:

1. **CU channel — computer use through cua-driver.** The agent observes and operates the real GUI: windows, accessibility trees, screenshots, keyboard, pointer, clipboard, menus, browser state, and window geometry. In the current cua-driver skill the core loop is `list_windows` or `launch_app` → `get_window_state` → act with a fresh `element_token` (`<snapshot_id>:<row>`) or a grounded pixel coordinate → verify from fresh state. `run_steps` batches actions and an end observation; `verify_state` evaluates bounded predicates; `set_window_frame`, `hotkey`, `press_key`, `type_text`, `set_value`, `scroll`, `zoom`, `clipboard_read/write`, `get_desktop_state`, and the browser-state family cover the rest. Prefer `delivery_mode:"background"`; treat foreground/desktop input as an explicit escalation. Large trees are bounded and diffed with `since`; old tokens are invalid after a newer read. Current parallel work is improving compatibility details such as `element_index` aliases, `verify_state` value reads, keyboard fallback, and auto-observe. Do not write new recipes that depend on those fixes until they are released; `element_token` remains the portable form.
2. **Native channel — the application's own programmable surface.** "Native" is deliberately broader than MCP. It can be:
   - an MCP server that wraps an application API (Fusion 360, Blender MCP);
   - a COM/OLE automation object (SolidWorks, Excel);
   - an embedded scripting engine or local socket bridge (Blender `bpy`, KiCad IPC);
   - a supported page-automation protocol or product built on it (Chrome DevTools for agents, Puppeteer, ChromeDriver; raw CDP is high-privilege and not a stable public Chrome API);
   - a first-party CLI or scripting bridge when it acts inside the application rather than merely editing files.

The channels are not interchangeable views of the same truth. The native channel knows **semantics**: object names, parameters, feature trees, mass properties, workbook formulas, DOM state, board constraints. The CU channel knows **presentation and interaction**: what is visible, which dialog appeared, whether a control is enabled, what the viewport looks like, what error the user would see. Hybrid operation means using each channel for what it can prove, then using the other channel to cover its blind spot.

## 2. Channel decision matrix

Default rule: **native first for precision, bulk work, and semantic queries; CU first for UI-only features, visual state, dialogs, and native-channel gaps.** If the user explicitly requires a human-like GUI operation, that method constraint wins over the default.

| Operation type | Preferred first channel | Why | Cross-check |
|---|---|---|---|
| Precise input: exact dimension, parameter, coordinate, formula, object name | Native | Deterministic units and object identity; no coordinate error | CU visual/viewport or browser/tree evidence that the expected item changed |
| Bulk operations: patterning, many rows/objects/features, repeated export, batch edits | Native | One API loop is faster and less error-prone than many GUI gestures | Query counts/properties natively; spot-check visible result through CU |
| Semantic queries: mass, volume, parameters, feature status, formulas, DOM text, board statistics | Native | Exact values, not OCR or accessibility inference | CU only when the user-visible display itself is the postcondition |
| UI-only or incompletely exposed features | CU | Some commands, preferences, add-in dialogs, cloud/account flows, and vendor-specific dialogs are not available or not proven through the API | Native query for the resulting document/model state when possible |
| Dialogs, warnings, login/license prompts, consent/error surfaces | CU | The dialog is presentation state; accessibility/screenshot evidence is often the only reliable signal | Native query after dismissal/confirmation to prove the operation resumed or completed |
| Visual state: viewport render, layout, selection highlight, canvas pixels, clipping, graphics artifacts | CU | The native model can be correct while the visible view is wrong, stale, clipped, or occluded | Native camera/object/query information explains what the pixels mean |
| Native error surfaces | Native first | API errors often include exact exception/class/hint | CU checks whether a modal error or warning is simultaneously blocking the app |
| CU ambiguity | CU for observation, then native grounding | UIA trees can be sparse, stale, truncated, virtualized, or missing custom-rendered content | Query object identity/parameter/state natively before acting |
| File format creation/conversion | Native or filesystem/CLI first when permitted | GUI export dialogs are slow and easy to misconfigure | Native export result plus filesystem evidence; CU only for dialog-only export settings |
| Human-like proof / usability testing | CU | The point is the user experience itself | Native state confirms the action did not merely look correct |

Never use CU to imitate a file operation the native channel can perform exactly. Never use the native channel to claim a visual result it did not observe.

## 3. The cross-verification loop

The central discipline is:

> **Every mutating action on one channel is verified on the other channel before the task is called complete.**

The loop is:

1. **Establish ownership and baseline.** Identify the exact app process/window through `list_windows`; identify the exact document/model/page/object through the native channel. Record names, counts, parameter values, or hashes that should change.
2. **Mutate once on the chosen channel.** Use native for precise/bulk/semantic mutations, CU for UI-only or visual-interaction mutations. Do not replay a partial or unknown mutation blindly.
3. **Read the mutation back on the same channel.** This catches transport and API errors but is not enough.
4. **Verify on the opposite channel.** Native mutation → CU visual or accessibility evidence. CU mutation → native semantic query. The verifier must be independent enough to catch the first channel's blind spot.
5. **Reconcile or stop.** If the two channels disagree, treat the task as unresolved. Refresh both once. If they still disagree, inspect for wrong document, stale window, dialog blockage, unit mismatch, asynchronous rebuild, or partial action. Do not average the answers; report the conflict.
6. **Checkpoint, not continuous polling.** Verify after meaningful state changes and before final claims. CU itself warns that action success and `effect` fields are not task success.

Why this makes agents reliable:

- **API blindness:** an API call can succeed in the wrong document, create geometry outside the current view, leave a modal dialog open, or produce a model whose visible appearance is wrong. It does not prove what the user sees.
- **CU blindness:** a screenshot/accessibility row can show a plausible control without proving the underlying object, units, feature type, or semantic value. Custom-rendered CAD viewports are often invisible to accessibility trees.
- **Asynchrony:** rebuilds, cloud sync, rendering, imports, and postings may lag the action. One channel can say "done" before the other has settled.
- **Identity confusion:** two documents/windows/tabs can have similar names. The native object identity and exact `(pid, window_id)` must be tied together before mutation.

### Worked example 1 — Fusion 360: API-created parametric box, CU-verified viewport

1. Native baseline: `get_scene_info` or `execute_code` reads active design name, body count, sketch count, user parameters.
2. Native mutation: create a sketch and rectangle in centimeters, extrude it, and read back body count/deltas.
3. Same-channel readback: query the new body name, bounding box, volume, and timeline feature.
4. Opposite-channel verification: `get_window_state` for the exact Fusion window with `include_screenshot`; optionally `zoom` the viewport. Confirm a solid is visible and no modal error is present. If the MCP/add-on supports `render_view`, that is useful evidence but not a substitute for CU when the claim is "what the user sees."
5. Reconciliation: if API says one body but the viewport is empty, use native camera/fit or `execute_code` to inspect visibility; use CU to check whether a dialog or wrong document tab is frontmost.

### Worked example 2 — SolidWorks: CU-approved warning, API-verified rebuild

1. CU baseline: exact SolidWorks window and dialog state. Native baseline: attach to the running `SldWorks.Application`; record active document title/type and a dimension's system value.
2. CU mutation: choose a visible warning/confirmation button that the API cannot safely dismiss or that is part of a vendor dialog.
3. Same-channel readback: fresh `get_window_state` shows the dialog closed.
4. Opposite-channel verification: through COM, read the feature/dimension state, rebuild error flags where available, document title, or mass property that should have changed.
5. Reconciliation: if the dialog closed but the semantic state did not change, do not click again automatically. Inspect for a second dialog, wrong active document, suppressed feature, or failed rebuild.

### Worked example 3 — Excel: COM-written formula, CU-verified visible sheet

1. Native baseline: attach to the exact Excel `Application`, workbook, worksheet; read cell value/formula and workbook dirty state.
2. Native mutation: write the formula/value through the Excel object model and calculate.
3. Same-channel readback: read `Range.Value2` and `Range.Formula` and save only if the task authorized saving.
4. Opposite-channel verification: `get_window_state` or screenshot of the exact Excel window shows the cell grid containing the expected displayed value and no warning banner/dialog. CU proves presentation, not formula semantics. In the validated Windows `.xlsx` proof, visible grid cells were exposed as UIA `DataItem`s only when the read had enough depth/element budget; their values matched COM `Range.Text` (formatted display), not necessarily `Range.Value2`.
5. Reconciliation: if COM says the formula is correct but the visible sheet differs, check worksheet identity, hidden rows/columns, calculation mode, merged cells, formatting, virtualization/scroll position, read truncation, and the active workbook window.

Excel-specific write caveat proven in V2-3: do not use cua-driver `set_value` on a grid `DataItem` as a workbook write or as proof of commit. It can produce a fresh UIA readback showing the value while COM proves the workbook never committed it. For GUI-path edits, click/select the cell, type the value plus Enter, then verify committed state through COM.

### Worked example 4 — Chromium: page-aware mutation, native-window verification

1. Native/page baseline: through a supported page-aware route (for example cua-driver `get_browser_state`/typed browser tools or Chrome DevTools for agents in an authorized browser), read the exact tab, URL, control state, and text.
2. Page mutation: fill or click the DOM control.
3. Same-channel readback: read DOM value/checked state/navigation result.
4. Opposite-channel verification: `get_window_state` on the exact browser window confirms the visible page/control state and detects browser chrome dialogs, captive-login surfaces, or permission prompts outside the DOM.
5. Reconciliation: if DOM state and visible state disagree, suspect an unselected tab, wrong target binding, stale refs, occlusion, or a browser-level modal.

## 4. Error recovery ladder

Use the ladder in order. Do not skip rungs whose prerequisite is absent, and never treat a refusal as permission to escalate.

### Rung 0 — prevent ambiguity

- Bind identity before mutation: exact app process/window on CU, exact document/object/page on native.
- Keep one controller per shared desktop and one owner per application instance.
- Prefer small, reversible mutations in an agent-owned scratch document.
- Snapshot before action; verify at checkpoints; treat `unknown` as unknown.

### Rung 1 — native capability gap → CU fallback in the same live session

Example: Fusion MCP exposes no high-level command for a vendor dialog or a particular workspace setting.

1. Confirm the gap from the capability map; do not assume absence from one failed call.
2. Keep the same document/session open. Do not start a second app instance unless explicitly owned.
3. Use CU against the exact existing window: fresh `get_window_state`, then `click`/`type_text`/`set_value` by fresh `element_token`; use pixels only from the same window screenshot when semantics cannot reach a custom surface.
4. Verify immediately on the opposite channel: query the native object/parameter/document state.
5. Record the gap in the skill's capability map as confirmed, not folklore.

### Rung 2 — CU ambiguity → API grounding

Example: a CAD viewport exposes no useful UIA rows, or two buttons have the same accessible label.

1. Stop before pixel guessing. Read `degraded_reason`, truncation, screenshot validity, and `hint`/`next_call` if present.
2. Query the native channel for object names, selection, active document, camera, dialog-blocking state, or expected semantic preconditions.
3. Use that grounding to choose a narrower CU query or an exact menu/control. A coordinate is legitimate only after a fresh valid screenshot grounds it.
4. After the CU action, verify semantically through native.

### Rung 3 — transport or channel failure

- Native MCP/server failure: inspect startup logs/config; do not mutate real agent config as a side effect. If only the native channel is down, CU may continue only for tasks whose postcondition can be visually verified. For precision/bulk tasks, stop or ask.
- COM/IPC failure: do not start a hidden second instance unless owned and permitted. Prefer attach-first semantics for user-open documents; create an isolated instance only for agent-owned scratch work.
- CU failure: follow cua-driver `hint`/`next_call`, refresh exact windows, and use background delivery first. Foreground/desktop delivery requires authorization because it can affect the user's screen.

### Rung 4 — combined escalation

If neither channel can prove the postcondition:

1. freeze mutations;
2. capture concise evidence (native error, CU state, exact object/window identities);
3. state which channel is blind or broken;
4. ask for the missing permission/setup or choose a narrower task;
5. optionally continue read-only exploration if safe.

## 5. Runtime channel discovery

At session start, build a channel inventory. Discovery must be read-only and must not launch heavy applications merely to probe them.

1. **Detect the task application.** Exact executable/product family, not just a window title.
2. **Enumerate MCP servers exposed by the host.** Server names are hints, not proof. Call a cheap `ping`/status/list operation if the server is already connected. A failing server is a broken native channel, not evidence the app lacks an API.
3. **Probe native bridge availability without launching the app:**
   - Windows COM: registry ProgID/type-library presence, installation path, and (only when appropriate) Running Object Table attachment. `New-Object -ComObject`/`Dispatch` can start the app; do not use it as a mere probe.
   - IPC/socket: configuration files, environment variables, documented socket paths, or a status/ping endpoint. Do not mutate state.
   - CLI: binary existence/version only. A version command must not open documents or sign in.
   - MCP stdio: check client-visible health; logs may reveal why initialize failed.
4. **Discover app instances through CU.** `list_windows`/`launch_app` only according to the task. Prefer attaching to an instance the user or agent already opened. Never hijack an unrelated document.
5. **Bind identities.** Match one native document/object with one exact `(pid, window_id)`. Titles help but are not proof.
6. **Select a mode:**
   - **Full hybrid:** both channels live.
   - **Native-only:** appropriate only for nonvisual filesystem/semantic outcomes.
   - **CU-only:** appropriate only for UI/visual outcomes or when native semantic proof is unnecessary/unavailable; be explicit about reduced confidence.
   - **Blocked:** neither channel can observe or prove the postcondition.
7. **Record the inventory in the run notes**: channel, transport, version, attach/start ownership, verified capabilities, and known gaps.

A suggested inventory record:

```json
{
  "app": "fusion360",
  "pid": 0,
  "window_id": 0,
  "document_identity": "native name/path/id",
  "ownership": "agent-owned-scratch|user-open-attached|unknown",
  "channels": {
    "cu": {"status": "available", "transport": "cua-driver", "notes": "exact window bound"},
    "native": {"status": "available|degraded|absent", "transport": "mcp|com|ipc|cli", "version": "", "notes": ""}
  },
  "mode": "full-hybrid|native-only|cu-only|blocked"
}
```

## 6. Safety and discipline rules

1. **Only drive instances you own or were explicitly authorized to attach to.** Never close, save over, sign out, delete, purchase, publish, share, or submit through a user's open work without explicit confirmation.
2. **Never fight the user.** If the user moves the mouse, edits the target, closes a dialog, or changes focus, stop and reobserve. Foreground and desktop input require explicit authorization. Background-first is the default because it preserves the user's frontmost app.
3. **Respect licensing, accounts, and consent.** Do not bypass activation, licensing, login, CAPTCHA, payment, permission, or anti-bot surfaces. Those belong to the user. Do not read or print secrets, tokens, cookies, or credentials.
4. **Treat local sockets as privileged.** Fusion/Blender-style bridges often have no authentication. Keep them loopback-only unless the user deliberately configures a trusted LAN. `execute_code` is arbitrary code execution inside the app.
5. **Treat COM as powerful.** Attaching to a running application can mutate the user's open document. Starting a COM instance can consume a license, open recovery state, or create a hidden process. Name ownership and cleanup.
6. **Treat browser debugging as high privilege.** CDP exposes pages, cookies, storage, and authenticated state. Prefer supported products/profiles and isolated profiles when login state is not needed.
7. **Do not bypass cua-driver refusals.** `hint` and `next_call` are the first recovery evidence. Foreground is a chosen escalation, not a silent fallback.
8. **Verify before destructive batch operations.** Native bulk edits are precise but can be precisely wrong at scale. Use scratch documents, counts, backups, and user confirmation where irreversible.
9. **State evidence narrowly.** "The click was delivered" is not "the feature was created." "The API returned success" is not "the viewport is correct."

## 7. Research-first grounding: what exists today

This methodology is not a claim that nobody has combined GUI and API automation. Modern agents already mix them, usually ad hoc:

- **Claude Code computer use** is explicitly positioned as the broadest and slowest route: Anthropic says Claude uses an MCP server when available, Bash when appropriate, browser tooling for browser work, and computer use when none of those reach the target. Its examples combine building software, launching it, clicking through it, and screenshotting results in one conversation. Source: <https://code.claude.com/docs/en/computer-use>
- **Anthropic's computer-use API tool** provides screenshot plus mouse/keyboard control as client-executed tool calls; the application running the loop remains responsible for executing actions and returning results. Source: <https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool>
- **OpenAI's computer-use documentation** supports both code execution against a browser/desktop runtime (for example Playwright or PyAutoGUI) and structured mouse/keyboard actions through the computer tool. It also notes that an integration can expose UI operations through function calling or remote MCP tools. Sources: <https://developers.openai.com/api/docs/guides/tools-computer-use> and <https://developers.openai.com/api/docs/guides/tools-computer-use-integration>
- **Codex/ChatGPT MCP support** connects local stdio or remote MCP servers and reads server instructions as cross-tool guidance. Source: <https://learn.chatgpt.com/docs/extend/mcp>
- **Cursor** provides opt-in computer use on self-hosted workers and separately supports MCP servers and browser control. Sources: <https://cursor.com/docs/cloud-agent/self-hosted/computer-use>, <https://cursor.com/docs/mcp>, <https://cursor.com/docs/agent/tools/browser>
- **Application-specific MCP/socket bridges already exist.** The Fusion server used on this machine bridges stdio MCP to a Fusion add-in over TCP; Blender's official experimental MCP integration uses the same broad shape. Sources: <https://github.com/faust-machines/fusion360-mcp-server>, <https://www.blender.org/lab/mcp-server/>
- **Long-standing native APIs are the other half.** Autodesk documents the Fusion object model and threading/unit rules; Dassault documents the SolidWorks API object model; Microsoft documents Excel's COM object model; KiCad documents its IPC API. Links are cited in the per-app skills.

What is different here is narrower and factual:

1. **The pairing is packaged as per-app skills.** An agent does not need to discover that Fusion, SolidWorks, Blender, KiCad, Excel, or a browser can be driven through two channels; the skill states both channels, their setup, capabilities, and gaps.
2. **Cross-verification is mandatory.** Existing agent behavior often uses one channel opportunistically and screenshots as a final check. Here every mutating action has an opposite-channel verification pair, with disagreement treated as unresolved.
3. **Recovery is bidirectional.** Native gaps fall back to CU in the same live session; CU ambiguity is grounded by native queries; combined failure escalates explicitly instead of silently retrying.
4. **Capability maps include negative knowledge.** Each skill must state what a channel cannot do or has not proven, so the agent does not hallucinate API coverage or click blindly.

This is an engineering discipline built from existing mechanisms, not a new automation protocol.

## 8. Minimum evidence standard for a hybrid task claim

A final claim should name evidence in this shape:

- mutation channel and exact operation;
- same-channel readback;
- opposite-channel verification;
- exact app/document identity;
- unresolved differences or limitations.

Example: "Created `Length=50 mm` through Fusion MCP in agent-owned design `W6-test`; `get_parameters` read it back as `50 mm`; the exact Fusion window screenshot showed the resized box and no error dialog. Cloud save was not tested."

## 9. Sources for cua-driver behavior

Local upstream cua-driver references read for this draft:

- `libs/cua-driver/rust/Skills/cua-driver/SKILL.md` — efficient loop, exact target selection, token discipline, batching, verification, refusal handling.
- `WORKFLOW.md` — observe/act/verify, `run_steps`, `run_script`, pixel grounding, filesystem and clipboard proof.
- `WINDOWS.md` — background-first Windows delivery, UIA Invoke behavior, PostMessage limitations, AUMID/launch rules, exact tool mapping.
- `BROWSER.md` — exact browser binding and typed page actions.
- Installed lazy schemas under `~/.gemini/antigravity/mcp/cua-driver/` — the machine-visible tool names and argument descriptions.

Those documents are the authority for CU usage. This methodology adds the native-channel pairing and cross-verification discipline; it does not override cua-driver safety rules.
