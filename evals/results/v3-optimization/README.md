# V3 optimization measurements — O1/O6 baseline evidence

## O1 latency profile (warmup-controlled, interleaved, medians of 4)

| operation | median | notes |
|---|---|---|
| get_window_state WITH screenshot | **318ms** | flat cost regardless of skeleton vs full detail |
| get_window_state tree-only | **44ms** | same window |
| click (element token) | ~65ms | already fast — no driver work needed |
| type_text | ~31ms | already fast |

**Screenshot capture is THE latency cost: ~274ms flat per capture.** Strong
circumstantial hypothesis for the driver-level fix: modern XAML/DirectComposition
windows fail the PrintWindow path (black sentinel), so every capture re-runs the
full fallback chain (PrintWindow -> black detection -> WGC attempt -> screen-region
BitBlt) with no caching of the working method per window. Fix direction: cache the
capture method decision per HWND; investigate before/after with the same harness.

**Inversion vs expectation: actions are fast, READS are slow.** Optimization
leverage is (a) don't capture what you don't need (usage + skill policy — shipped),
(b) capture-method caching (driver work, specced above).

## O6 response composition

Default Notepad read: content 2,365B + structuredContent 2,858B — near-total
duplication on the wire (~55%). Caveat recorded: whether this costs model tokens
depends on what the harness forwards to the model (most forward content[] only);
the dedup fix is deprioritized behind latency work pending evidence of real
harness forwarding cost.

## O2 second independent eval (GPT-6.2-sol, post-skill-fixes)

Still 6/10 but for sharper reasons: ALL documented guidance was absorbed (PID
diffing, drill, verify_state, menu cleanup, ownership conservatism). Remaining
blockers are driver-level, now precisely specced:
1. Paint canvas background drag: posts fine (synthetic-pen injection path already
   exists for drop-prone surfaces) yet no stroke lands — needs a dedicated
   debugging session with instrumentation, NOT a blind patch. Analysis: blanket
   canvas refusal is wrong (chrome clicks in the same windows DO work); the
   honest fix direction is verification-aware escalation messaging.
2. `screenshot_context_missing` message leads with a resize red herring instead
   of the common case (tree-only reads) — patch prepared, pending rebuild batch.
3. Drag next_call advice (drop/Move-control semantics) misleads for canvas strokes.
4. SkyLight parenthetical noise in every list_windows result — patch prepared.

Driver rebuild batch deferred to next session: compile cycle exceeds remaining
session budget; patches are specced in STATE.md.

## O5 pixel_act proof (completed same session)

`tools/pixel_act.py` end-to-end on Notepad: capture-only read (360ms) -> Holo
grounding of "text editing area" (511ms, xy 701,301) -> driver click+type at
screenshot-pixel coordinates (435ms) -> independent UIA verification: **text
present = True**. GPU server terminated after. Two integration bugs found and
fixed by testing: mmproj filename, and the actuation contract (driver pixel
rung is click/type_text with x,y in window-local screenshot pixels — no mouse
tool). Total pixel-lane action cost ~1.3s warm.

## O3 verification economics baseline (o3-verification-baseline.json)

Per-operation medians, Notepad, tree-only:
- type action: 43ms / 488B response
- verify_state: **222ms** / 431B — 5x the action's latency; dominates careful loops
- since-diff re-read: 51ms / 1,074B — cheap; the correct verification pattern
- fresh full read: 49ms / 6,389B (with structured) — 6x the bytes of a diff read

Verification share of a type+verify+re-read loop: **86% latency**. Targets:
(a) investigate why verify_state costs 222ms (internal tree walk? settle
polling? screenshot?) — biggest single lever; (b) encode since-diff re-reads
as the default verification pattern in skills; (c) batch verify predicates.

## FALSE-REGRESSION INCIDENT — RESOLVED (2026-11-30)

The post-merge "regression" (8/6/2) was a harness artifact: after PR#2's
portability refactor removed hardcoded fork paths, driverless eval runs
resolved to the official installed driver (LOCALAPPDATA) instead of the
fork. Every failing run tested the wrong binary. Fixed in kit d89e9ad —
resolution now goes through tools/resolve.py machine config. Contributor
input work (mouse hover-settle, same-pid restore logic) restored in full;
the merge is validated green with it intact.

OPERATIONAL RULE henceforth: before trusting any eval result, check
driver_path in the results JSON — confirm it is the binary you meant to test.

## O1 CAPTURE LATENCY — SOLVED (2026-11-30)

Root cause confirmed in source: every WGC capture built a D3D11 device,
WinRT frame pool, and capture session from scratch, then tore them down —
a flat ~296ms on XAML windows regardless of anything.

Fix: persistent per-window capture sessions (wgc.rs). The pool keeps
accumulating frames as DWM composes, so warm captures are frame-grab only.
Correctness: WGC only produces frames when content changes, so an empty
queue means the retained copy IS current — after a 48ms late-frame wait
covering the compositor-latency race. Sessions dropped on resize/death/
copy-failure/120s-idle, LRU-capped at 8.

Measured on XAML Notepad capture-only reads:
- cold (session creation): 337ms — unchanged, once per window
- warm: **122ms median vs 296ms — 2.4x faster**, freshness verified
  (post-typing capture serves the new frame), static consistent
- remaining warm cost: frame copy + PNG encode + file write, inherent

Second-order win not taken: Arc-sharing the retained BGRA instead of
clone (~1-2ms memcpy) — not worth the complexity at this scale.
