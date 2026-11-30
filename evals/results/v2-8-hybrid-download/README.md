# V2-8 — hybrid lane viability: measured answer

Two proofs pinning down whether combining lanes (DOM/GUI/filesystem) is viable
and when it is necessary. Fixture: local http server (`evals/fixtures/dl-site/`),
agent-browser as DOM lane, cua-driver as GUI lane, sha256 filesystem checks as
independent ground truth.

## Proof 1 — file download across three lanes (`hybrid-download-proof.json`)

- DOM lane: open 2.7s, click **59ms** — the page action is nearly free.
- Neither the DOM lane nor page JS can prove a download happened — that state
  lives outside the page. Only the **filesystem lane** could verify:
  `hybrid-payload.bin` arrived, sha256 exact match.
- GUI lane owned native browser state (download completed silently — nothing
  to act on, correctly observed as such).
- **Lesson: lane composition mirrors where state lives. No single lane could
  both perform and verify this task.**

## Proof 2 — the occlusion trap (`hybrid-occlusion-proof.json`)

A button fully covered by a modal overlay. Three automation styles diverge:

| style | result | faithful? |
|---|---|---|
| raw JS `el.click()` | count 0 → **1** — a user-impossible state | **lies**: no hit-testing |
| agent-browser click | count stays 0, **refused with actionable guidance** ("input would land on the covering element — dismiss or interact with it first") | yes — hit-tested, honest |
| cua-driver native read | overlay visible in the native tree | yes — user-visible truth |

## Verdict: viable — and the failure modes are now mapped

The hybrid lane is not just viable, it is the correctness architecture:
1. **DOM lane for acting in pages** — milliseconds, cheapest tokens, and
   agent-browser specifically is hit-test-faithful with occlusion guidance
   (better than its docs implied — measured here for the first time).
2. **GUI lane for what the user actually sees** — native chrome, overlays,
   rendering truth, everything outside the page sandbox.
3. **Independent-channel verification always** — filesystem/COM/native state,
   never the same channel that performed the action.
4. Never use raw-JS DOM manipulation for consequential actions: it can produce
   states no user could produce, and nothing downstream will catch it.

Cost shape: the hybrid premium is one small native read (~2-8KB skeleton) per
verification — negligible against the cost of acting on a lie.
