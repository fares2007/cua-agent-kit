# V2-5 small-model cascade — measurement and live prototype

Date: 2026-11-29/30
Host: Windows 11, RTX 5080 16 GB, Python 3.13, torch 2.14.0+cpu, llama.cpp win-cuda13

The cascade tiers from MEGAPLAN, each measured live on this host:

```
L0  extraction   agent-browser / UIA accessibility snapshot — free, no model
L1  tiny scorer  cua-s1-forms (706K params, CPU) — per-element fill/check/click/skip
L2  VLM sidekick Holo1.5-3B Q4_K_M on RTX 5080 — pixel grounding when L0/L1 can't decide
L3  frontier     gets pixels ONLY on deliberate escalation — not measured here (that's the point)
```

## L1 tiny scorer — live end-to-end proof (`cascade-form-proof.json`)

Same local form task as the V2-4 browser bake-off (fill Name/Message, submit, verify exact result), 3 runs per mode:

| Mode | Passes | Median duration | Frontier-visible bytes (est) |
|---|---:|---:|---:|
| direct agent-browser loop | 3/3 | 1.645 s | 663 |
| cascade (L0 + cua-s1-forms) | 3/3 | 1.621 s | 305 |

- **Frontier byte reduction: 54% on the smallest possible form** (3 candidates). The saving scales with form size: the direct agent must read the full snapshot to choose every action; the cascade reads only a compact executed-decision summary plus a verification report. Extraction and scorer bytes are reported separately in the JSON, not hidden.
- The tiny scorer decided all three elements correctly in every run: fill Name (confidence 0.948), fill Message (0.782), click Submit (0.9997).
- **Cost of the scorer: 3.2 ms median for the whole form on CPU**, 12 ms checkpoint load, 2.8 MB weights, zero GPU. Model input was 506 bytes of byte-encoded context+options.
- Runner: `../../cascade_form_proof.py`; raw log `proof-output.log`.
- Checkpoint: `cua-ai/cua-s1-forms` pinned revision `4a7a9f42a3d42e6dfbd111c0c843e37ac50f1332` (2.8 MB, safetensors — no pickle).

Honest scope: this is one simple in-distribution form. cua-s1-forms is documented by its authors as 97.5% in-distribution but only 29.3% on out-of-distribution concept labels, where it answers confident `skip` — the cascade treats it as a fast first tier whose low-confidence or skip outcomes escalate, never as ground truth.

## Escalation mechanism (`../v2-5-escalation-demo/cascade-form-proof.json`)

Same runner at `--threshold 0.95`: the two fill decisions (0.948, 0.782) fall below threshold and are reported in `escalated` instead of being executed; only the 0.9997 click executes locally and the task correctly fails verification rather than guessing. This is the intended trigger shape: below-threshold decisions go to L2 (VLM sidekick) or L3 (frontier) instead of acting. Prototype caveat: execution ordering/dependency guards are minimal — a production cascade must not click submit before escalated fills resolve.

## L2 VLM sidekick — measured (`vlm-sidekick-probe.json`)

Holo1.5-3B Q4_K_M (Qwen2.5-VL-3B finetune, llama.cpp `-ngl 99`, ctx 8192) grounding elements in a real 1264x625 screenshot of the same eval form:

- **9/9 predicted points inside target element bounds** (Submit button, Name field, Message area), `cache_prompt=false` so every measurement is a full fresh vision prefill.
- **Median cold latency 280 ms** per grounding decision on the RTX 5080 (min 265, max 428; the first-ever call after server start cost 2.1 s of CUDA/vision warmup — keep the server resident).
- **VRAM delta ~4.1 GB** including the Q8 mmproj vision encoder; server was terminated after measurement and VRAM returned to baseline.
- **Cost per screenshot: ~1,029 prompt tokens at 1264x625.** This is the number that justifies the cascade: pixels are 20-30x more expensive per observation than the tiny scorer's byte input, so they must be reserved for escalation.
- Caveat: with the naive "Locate the X" prompt, predicted points cluster at the top-left edge of elements (x=40) — functional for wide inputs but not centered clicks. A production sidekick needs the Holo prompt format from the cookbook or a center-click postprocess (validate then bias to element center).
- Probe script: `../../vlm_sidekick_probe.py`; raw rows in `vlm-sidekick-probe.json`.

### L2 loop closure, proven end-to-end (`../v2-5-vlm-loop/vlm-loop-proof.json`)

`../../vlm_loop_proof.py` closes the full pixel-only loop on the same form: one screenshot, then for each target Holo1.5-3B grounds the coordinates, agent-browser `mouse move/down/up` clicks exactly there, real keystrokes type into whatever received focus, and the submit click lands the same way. **Pass: exact `submitted name=Ada; message=cua-browser-check` verified in a fresh snapshot, 2.69 s total, zero accessibility refs or DOM selectors used for any action.** Grounding per step: 378 ms cold first call, then 76-82 ms. The top-left-edge coordinate bias did not matter on this form because every target is wide; small dense targets still need center-correction or better prompts.

## Token economics per task (this harness, measured)

| Tier | Input cost per decision round | Latency | When to use |
|---|---:|---:|---|
| L0 snapshot parse | 143-534 B snapshot | ~0 ms (string parse) | always, first |
| L1 cua-s1-forms | ~506 B byte-encoded | ~3 ms CPU | form-like fill/check/click/skip with confidence ≥ threshold |
| L2 Holo1.5-3B | ~1,029 image tokens + instruction | ~280 ms GPU | visual grounding, ambiguous/no-a11y surfaces, low-confidence escalations |
| L3 frontier | full screenshot + task context (≫1,029 tokens plus reasoning) | seconds | deliberate escalation only: CAD viewports, visual ambiguity, judgment calls |

The previous baseline behavior — frontier reads snapshots/pixels for every micro-decision — costs the L3 row's price at every step. The measured cascade keeps the same task success rate (3/3 = 3/3) while the frontier sees 54% fewer bytes even on a 3-element form, and nothing at all beyond the task spec when every decision stays in L1.

## What is NOT yet proven

- Generalization beyond one simple form: multi-page forms, OOD field labels, dynamic SPAs.
- Frontier escalation quality — no LLM credential exists on this host; the escalation mechanism is demonstrated, its downstream consumer is not.
- Sustained operation: memory residency, multi-window interference, model-serving lifecycle automation.
