---
name: small-model-cascade
description: Use when deciding how much model to spend on a GUI automation step. Routes each micro-decision through the cheapest sufficient tier — free extraction, tiny CPU scorers, a local VLM sidekick, then frontier pixels only on deliberate escalation — with measured costs and latency for each tier. Use for form filling, repetitive UI tasks, token-cost reduction, and local-model computer use.
metadata:
  validation: live-validated-windows-local-form
  platforms: windows-validated
---

# Small-model cascade for computer use

Measured live on this kit's eval harness (evidence: `evals/results/v2-5-small-model-cascade/`). The principle: **never spend frontier tokens on a decision a cheaper model can make with confidence.** Pixels cost ~1,029 tokens per screenshot even for a small local VLM; a tiny byte-level scorer costs ~500 bytes and 3 ms.

## The tiers, in routing order

1. **L0 extraction — free.** Parse the accessibility/DOM snapshot (agent-browser refs, cua-driver UIA tree). No model at all. Many actions resolve here structurally: unique labeled button, exact field names.
2. **L1 tiny scorer — CPU milliseconds.** `cua-s1-forms` (706K params, 2.8 MB safetensors, `cua-ai/cua-s1-forms`) scores every element x action in one batched forward pass: ~3 ms for a small form on CPU. Measured live: correct fill/fill/click decisions at 0.78-0.9997 confidence, task passes 3/3 with the frontier seeing 54% fewer bytes than a direct agent loop — on a 3-element form; the saving grows with form size.
3. **L2 VLM sidekick — local GPU, ~280 ms, loop-proven.** Pixel-only end-to-end proof: screenshot → Holo1.5-3B coordinates → `agent-browser mouse move/down/up` → real keystrokes — the eval form completed and verified in 2.69 s with zero a11y refs or DOM selectors (`evals/results/v2-5-vlm-loop/`). Holo1.5-3B Q4_K_M through llama.cpp (`-ngl 99`, needs ~4.1 GB VRAM with the Q8 mmproj) grounds elements in pixels at 9/9 accuracy on the eval form, ~280 ms per cold decision on an RTX 5080. Use for visual-only surfaces, low-confidence L1 escalations, and a11y-free canvases. Keep the server resident — first-call warmup is ~2.1 s. Shut it down when the task ends; never leave it holding VRAM.
4. **L3 frontier — deliberate escalation only.** CAD viewports, genuine visual ambiguity, judgment calls, anything irreversible. This is where full screenshots plus reasoning belong — the user explicitly wants frontier pixels when necessary, just not for every micro-decision.

## The validation layer is mandatory, not optional

Measured on a 13-candidate stress form (`evals/results/v2-6-cascade-stress/`): cua-s1-forms goes 12/13, and the miss is a **0.928-confident wrong skip** — invisible to any confidence threshold, and context-sensitive (the same field/entity pair scores 0.992-fill under a different form title). Never trust raw scorer output. Three deterministic rules make it safe:

1. **Entity-consumption audit** — an unconsumed supplied entity plus remaining empty fields means escalate the pairing, never submit incomplete.
2. **Post-fill re-observation** — re-read after filling; every filled field must hold the entity value.
3. **Submit gating** — submit never executes with unresolved escalations. Worst case becomes safe non-submission, never silent corrupt submission.

With the layer: 3/3 exact pass on the stress form, frontier cost 250 bytes vs 2,137 direct — **88% reduction, matching external agent-desktop claims on this kit's own harness**, at 8.65 ms of CPU inference for 13 elements.

## The invocable tool: `tools/cascade_form.py`

Validated live: two-phase form completion with exact verification and enforced safety. Use it instead of hand-driving forms:

```bash
# phase 1 — cheap mass execution, compact escalation output
python tools/cascade_form.py --url <url> --entities '{"First name":"Maya",...}'   --session myform --keep-open
# read the JSON: if status=needs-resolution, YOU answer the small pairing
# question (this is the intended frontier spend — ~150 bytes, not snapshots)
# phase 2 — resume same session with your answer
python tools/cascade_form.py --session myform --resume --entities '<same json>'   --resolutions '{"Surname":"Last name"}' --submit --verify-text '<exact expected text>'
```

Proven properties on the stress form: phase 1 executes all confident fills/checks in ~10 ms of CPU inference and reports only the ambiguous residue; phase 2 resolves, submits, verifies exactly. Submit is **hard-blocked** while escalations are unanswered (verified live). The coverage audit understands resume: entities already present as field values never re-escalate. Always pass the same `--title` in both phases — scorer decisions are context-sensitive, and a consistent neutral title is the robust choice.

## Operating rules

- **Confidence-gated escalation, never silent fallback.** Decisions below threshold must escalate visibly (the V2-5 demo: at threshold 0.95, fills at 0.948/0.782 correctly escalated instead of acting). A tiny scorer's confident `skip` on out-of-distribution labels is a known failure mode of cua-s1-forms (29.3% OOD accuracy) — treat skip-plus-low-margin as escalation, not success.
- **Ordering matters.** Fills before checks before clicks; never let a high-confidence submit execute while earlier fills are still escalated or unverified.
- **Verify through an independent channel.** Same rule as every hybrid lane: the tier that acted is not the tier that proves. The eval proof verifies through exact result text in a fresh snapshot.
- **cua-s1-forms input shape:** `render_context(form_title, element)` + entity options `fill <label>: <value>` then fixed `check/click/skip`, batched through `ByteCollator`, softmax over options. See `evals/cascade_form_proof.py` `score_elements` for the working 30-line integration.
- **VLM prompting, measured:** the prompt decides the point geometry. "Locate the X" returns top-left-edge points like (40, 321) — wrong for small buttons. **"Locate the center of the X" or "Point to the middle of X" returns true centers — measured (102, 327) vs ground truth (111, 335) on the eval Submit button.** Always prompt for center/middle and validate before clicking.

## Model inventory for this host

| Model | Size | Cost | Measured | Role |
|---|---:|---:|---|---|
| cua-s1-forms | 0.71M | CPU trivial, 2.8 MB | 3.2 ms/form | form fill/check/click/skip |
| Holo1.5-3B Q4_K_M | 3B | ~4.1 GB VRAM | 280 ms/grounding, 9/9 hits | pixel localization sidekick |
| UI-TARS-1.5-7B Q4_K_M | 7B | 6.5 GB VRAM measured | **353 ms/decision, 9/9 hits, center-accurate (~5px)** | default sidekick when VRAM allows; see `evals/results/vlm-headtohead/` |
| cua-s1-4b-0.2 | 4B LoRA + 9.3 GB base | heavy | not measured on CUDA; upstream measured mps/cpu only | general element/action decisions |

Check `nvidia-smi` free VRAM before loading any GPU model: >=8 GB free can host a 7B Q4, 3-7 GB fits Holo1.5-3B, below that stay on L0/L1 and harness-native tools. Terminate llama-server when done.

## Reproduce

```powershell
python evals/cascade_form_proof.py --node-root D:\cua-browser-lanes \
  --cua-s1-src <repo>\cua\libs\cua-s1\python\src \
  --checkpoint D:\cua-s1-models\cua-s1-forms\cua-s1-forms.safetensors \
  --runs 3 --out evals/results\v2-5-small-model-cascade
python evals/vlm_sidekick_probe.py --llama-server <llama-server.exe> \
  --model D:\cua-s1-models\Holo1.5-3B-GGUF\Holo1.5-3B.Q4_K_M.gguf \
  --mmproj D:\cua-s1-models\Holo1.5-3B-GGUF\Holo1.5-3B.mmproj-Q8_0.gguf \
  --screenshot <form.png> --out <outdir>
```

Measured negative: Microsoft Florence-2-base-ft scores 0/3 on GUI phrase grounding (degenerates to whole image; natural-image training does not transfer to screens) and needs pinned transformers 4.x. See `evals/results/vlm-headtohead/NANO-AND-FLORENCE.md`.

## Machine-local tool configuration

`tools/pixel_act.py` and `tools/cascade_form.py` resolve their dependencies
(driver, llama-server, VLM models, agent-browser, cua-s1) in this order:
explicit CLI flag > env var > **`~/.cua-agent-kit.json`** > PATH/standard dirs.
The JSON file is per-machine and never committed. Keys: `driver`,
`llama_server`, `browser_node_root`, `vlm_root`, `cua_s1_src`, `checkpoint`.
Write it once per machine and the tools run with no flags beyond the task itself.

