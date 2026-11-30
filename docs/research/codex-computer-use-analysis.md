# Codex Computer Use — reverse-engineered architecture (2026-11-30)

Sources: official plugin docs (`~/.codex/plugins/cache/openai-bundled/computer-use/26.1120.50957/`),
`@oai/sky` v0.7.26 package inside the ChatGPT/Codex MSIX app
(`OpenAI.Codex_26.1120.6357.0_x64__2p2nqsd0c76g0/app/resources/cua_node/`),
strings analysis of `codex-computer-use.exe` (1.5MB, Rust, private crates
from `openai.firewall.socket.dev` registry). Evidence in `D:\rea-work\`.

## Architecture

```
Codex agent → cua_repl MCP (one tool: js) → node_repl.exe (custom Node
v24.22.3-cua.1) → @oai/sky JS client → in-process/spawned
codex-computer-use.exe (1.5MB Rust native) → SendInput + UIA + WGC
```

Key difference from cua-driver's shape: the agent emits **JavaScript
programs** into a persistent REPL, not one MCP tool call per action.
One `js` call can list windows, pick a target, click, re-observe, and
return only the distilled result — an entire multi-step episode is ONE
model-tool round trip. The skill docs mandate a two-cell discipline
(observe, stop, then act+refresh) but the transport allows arbitrary
orchestration inside a single call.

## What makes it fast (evidence-backed)

1. **Persistent cached capture sessions** — string:
   `computer-use cached capture session failed:`. WGC sessions are
   created once per window and reused, exactly the optimization shipped
   in cua-driver 8bef9f3 (296ms→122ms warm). They never paid the
   cold-setup cost per read in the first place.
2. **WIC encoding with quality control** — strings: `BitmapPropertySet`,
   `ImageQuality`, `BitmapTypedValue`. Quality implies JPEG-class encoding
   (WIC PNG has no quality knob): ~5-10x faster encode than PNG and much
   smaller payloads than our PNG path.
3. **Pervasive UIA caching** — cached app state, cached bounds, cached
   runtime IDs, cached secondary actions. Element identity validated
   against cache instead of re-walking trees per action.
4. **Actions auto-activate the target window** — no separate foreground
   dance per action; input methods activate implicitly (documented in
   api.md). Compare our focus-borrow/restore choreography.
5. **Tiny native binary** — 1.5MB vs our ~15MB driver. Minimal deps,
   fast startup, direct windows-rs 0.61.3 bindings.
6. **Observation-bound tokens, same as ours** — screenshot IDs and
   element indexes valid only for the observation that produced them;
   re-observation required after actions. Same correctness discipline,
   so their speed is NOT from skipping validation — it is from the
   transport (in-process JS orchestration) and the capture/encode path.
7. **Overlay cursor** — `SetCursorPos initial overlay cursor position`:
   a virtual cursor overlay is rendered for visual feedback, decoupled
   from actual input injection.

## Action vocabulary (api.md)

click (element_index or x/y + screenshotId), press_key (X keysym chords),
type_text, scroll (coordinate-anchored deltas), set_value (indexed
editable), drag, perform_secondary_action, activate_window (escape hatch),
list_apps (with usage stats: useCount, lastUsedDate), get_window_state
(include_screenshot default true / include_text default false).

## Policy layer (open-source codex-rs confirms)

Per-app allow/deny requirements (Windows: publisher+product+binary name
or AUMID), allow_locked_computer_use, persistent approval, guardian
evidence capture. Hard denies: no terminal apps, no Run dialog, no auth
dialogs, no password managers, no Windows key chords.

## Actionable adaptations for cua-driver (priority order)

A1. **JPEG screenshot option** — add `format:"jpeg", quality` to
    screenshot capture via WIC or a fast encoder. Expected: big encode
    win on top of the WGC session win already shipped. This is the
    largest remaining capture-pipeline cost.
A2. **Batch/programmatic action API** — an `evaluate`/batch tool that
    runs a small script of actions+reads inside the driver process,
    returning distilled results. Collapses N MCP round trips to 1.
    (Partially exists: run_steps — extend it with reads+conditionals.)
A3. **Auto-activation inside input methods** — input actions activate
    the target window implicitly when permitted, removing the separate
    foreground choreography from agent-visible cost.
A4. **UIA element-cache validation** — cache runtime IDs/bounds per
    snapshot and validate actions against cache instead of re-walking.
A5. list_apps usage stats (useCount/lastUsedDate) — cheap, improves
    target selection UX.
