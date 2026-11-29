# Per-app hybrid skill template

Copy this file when creating `skills/hybrid/<app>/SKILL.md`. Replace every angle-bracket placeholder. Delete rows that truly do not apply; do not delete uncertainty — mark it `assumed` or `unverified`.

The file must remain a valid agent skill: YAML frontmatter, then concise operational instructions. Put long citations, setup archaeology, and worked examples in sibling files when needed.

```markdown
---
name: hybrid-<app-id>
description: Use when operating <application name> through both cua-driver computer use and its native <MCP/COM/IPC/CLI/scripting> channel. Covers channel selection, cross-verification, recovery, and safety for <domain>.
metadata:
  app_id: <stable lowercase id>
  native_channel_type: <mcp|com|ipc|embedded-python|cdp|cli|mixed>
  validation: <none|static|partial-live|live-validated>
  platforms: <windows|macos|linux combinations>
---

# Hybrid <application name>

## Scope and ownership

Use this skill only for <application/version family>. Before mutating anything, classify the target as one of:

- `agent-owned-scratch`: created by this run; preferred for experiments;
- `user-open-attached`: explicitly authorized attachment; read first, mutate only the requested object;
- `unknown`: stop until identity/ownership is resolved.

Never close, save over, sign out, delete, publish, or otherwise damage user work unless the user explicitly asks and confirms the exact object.

## Channels

### CU channel: cua-driver

Documented use:

1. `list_windows` or `launch_app` -> exact `(pid, window_id)`.
2. `get_window_state({pid, window_id, query})` -> fresh snapshot. Use `element_token` values of the form `<snapshot_id>:<row>`.
3. Act with `click`, `type_text`, `set_value`, `hotkey`, `press_key`, `scroll`, or batched `run_steps`; use `delivery_mode:"background"` by default.
4. Verify at checkpoints with fresh `get_window_state`, `verify_state`, `zoom`, or screenshot evidence. Treat `unknown` as not proven.

Application-specific CU notes:

- Window/process names: <names>
- Accessibility quality: <good|sparse|custom canvas|unverified>
- Pixel/canvas precautions: <notes>
- Dialogs/banners to expect: <notes>

### Native channel: <type and name>

Transport: <MCP stdio/TCP/COM/IPC/CLI/embedded scripting>
Root/object entry point: <root object/client/session>
Setup: <short setup; link to sibling file for detail>
Health check: <cheap non-mutating command>
Units: <documented internal units>
Threading/session constraints: <main thread, attach semantics, concurrency, etc.>

Native setup status on this machine/upstream:

- Verified: <facts actually inspected or run>
- Assumed: <facts from documentation but not locally run>
- Broken/missing: <facts and remediation>

## Capability map

Mark each row `verified`, `docs-only`, or `unverified`. "Cannot do" means the exposed channel cannot do it or no reliable method is currently known; do not overclaim from a generic API reference.

| Capability | Native channel | CU channel | Preferred | Evidence/status |
|---|---:|---:|---|---|
| Discover/open target document/project | <yes/no/how> | <yes/no/how> | <native/cu/either> | <status+source> |
| Inspect semantic state |  |  | native |  |
| Precise parameter/value mutation |  |  | native |  |
| Bulk edit/export |  |  | native |  |
| Visual viewport/render inspection |  |  | cu |  |
| Dialog/error handling |  |  | cu |  |
| Selection/interactive gestures |  |  | cu or native, as proven |  |
| Save/share/cloud/account operations |  |  | case-by-case, user consent |  |
| <app-specific capability> |  |  |  |  |

Explicit native-channel cannot-do / not-proven list:

- <gap>
- <gap>

Explicit CU-channel cannot-do / not-proven list:

- cannot prove semantic truth from pixels or accessibility alone;
- <app-specific gap>
- <app-specific gap>

## Channel decision table

| Task shape | First channel | Fallback | Required opposite-channel verification |
|---|---|---|---|
| Exact semantic mutation | native | CU only if native lacks the capability | CU visible/window state |
| Bulk operation | native | usually none; stop if unverifiable | CU spot-check plus native counts |
| UI-only command/dialog | CU | native query for resulting state | native semantic query |
| Visual/render/layout task | CU | native camera/object query | native object identity/query |
| Semantic query | native | CU only for user-visible display question | CU if the claim is visible state |
| Human-like usability proof | CU | none | native postcondition query |

## Verification pairs

Define concrete pairs before mutation. Use these examples as the minimum shape; adapt names to the app.

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| Native: <operation> | <exact query> | CU `get_window_state`/screenshot of exact window | wrong doc, modal block, async rebuild, visual failure |
| Native bulk: <operation> | <counts/properties> | CU spot-check visible artifact/no error dialog | partial bulk failure or wrong object set |
| CU: <button/dialog action> | fresh CU state shows control/dialog result | native query `<semantic state>` | click landed but operation did not commit |
| CU: <gesture/canvas edit> | fresh CU screenshot/tree | native object/parameter query | visual movement without model change, or wrong entity |

Disagreement protocol: refresh each channel once; check object identity, unit conversion, active document, occlusion, async rebuild, and modal blockage; then stop and report the conflict. Never average conflicting evidence.

## Recovery recipes

### Native capability gap -> CU fallback

1. Confirm the gap in the capability map.
2. Keep the same live document/session.
3. Re-read the exact CU window; use a fresh element token or screenshot-grounded pixel only when semantics cannot reach it.
4. After the action, query native semantic state.
5. Record the newly confirmed gap/result.

### CU ambiguity -> native grounding

1. Stop before guessing pixels.
2. Query native active document/object/selection/camera/state.
3. Narrow the CU query or use the grounded native fact to choose a menu/control.
4. Verify the CU mutation natively.

### Transport failure

- MCP/IPC down: inspect configured command/logs read-only; do not rewrite user config as a side effect. Continue CU-only only if visual proof is sufficient.
- COM absent/not running: do not use a start-capable call merely as a probe. Attach only to an authorized running instance or deliberately create an owned instance.
- CU degraded: follow `hint`/`next_call`; background first; foreground/desktop only with authorization.

## Worked task flows

Include 3-8 concise flows. Each flow must name channel, action, verification pair, and validation status.

1. <flow>
2. <flow>
3. <flow>

## Safety notes

- <licensing/account notes>
- <local socket/auth notes>
- <arbitrary code execution notes>
- <file save/export/share notes>
- Never touch credentials or bypass licensing/login/consent.

## Validation status

- Verified statically: <what>
- Verified live: <what, or none>
- Assumed from vendor documentation: <what>
- Pending integration validation: <exact tests>

## Sources

- <vendor API docs URL>
- <channel/protocol docs URL>
- <local evidence file/path, if applicable>
```

## Authoring rules for maintainers

1. **Be precise about verification.** `docs-only` is not failure; hiding it is.
2. **Do not turn a broad API into a broad claim.** An API object existing does not mean the bridge exposes it or the recipe works.
3. **Keep negative capability lists current.** They are what stop blind clicking and hallucinated API coverage.
4. **Every mutation has a pair.** If no opposite-channel check exists, the task is not full-hybrid and the final claim must say so.
5. **Cite primary sources where possible.** Vendor object-model docs, protocol docs, package metadata, and inspected local files beat blog posts.
6. **Do not edit real user agent configs from a skill.** Skills may document the correct config; installers must ask before changing configuration.
