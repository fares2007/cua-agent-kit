# Negative results: cua-s1-nano (text) and Microsoft Florence-2 for the cascade lanes

Measured 2026-11-29 in response to "were the small specialized cua/microsoft
models tested?". Both are honest negative results — valuable because they
justify the cascade's actual tier choices.

## cua-s1-nano-0.1 (text modality, 855,296 params, CPU)

- Cold load 31ms; per-batch scoring 4-7ms for 4-6 candidates — speed is real.
- BUT: decision quality on realistic form/stress contexts is unusable in both
  tested input formats:
  - naive per-element action classification (wrong format): 1/10, saturated.
  - faithful training format (pseudo-element per candidate action, click/skip
    binary, ax_tree with instruction+history+frames, per the bench datagen
    contract in `cua-bench-s1/datagen/cua_bench_basic.py`): click probability
    saturates at 1.000 for EVERY candidate including clicking "Cancel" — no
    discrimination (`nano-faithful-probe.json`).
- Diagnostic on raw logits: the model IS input-sensitive (click logits range
  -14.5 to +6.2) but the sensitivity is anti-correlated with correctness on
  our tasks — degenerate/gibberish contexts score higher click logits than
  meaningful in-format ones (`nano-stress-probe.json`).
- Consistent with the model card's own warning: trained on the 13 cua-bench
  basic envs, "not a general-purpose assistant... do not treat a result on one
  task family as evidence of reliability outside it."
- **Conclusion: not a drop-in general decision tier.** The nano architecture
  (parallel option scoring, milliseconds on CPU) is exactly right; the 0.1
  checkpoint just doesn't generalize beyond its training task family. This is
  the strongest possible evidence for the cascade's deterministic validation
  layer: small-model confidence alone is never sufficient.

## Microsoft Florence-2-base-ft (231M params, phrase grounding)

- Dependency cost is real: transformers 5.x native classes are broken for this
  checkpoint (missing weights on load, processor incompatibility). Required a
  pinned venv (transformers 4.48.3 + einops + timm + trust_remote_code).
  Evidence of ecosystem fragility vs the GGUF/llama.cpp lane.
- Once loaded: 2.8s load, ~850ms per grounding decision on CPU (no server,
  no GPU needed — the one operational advantage).
- Grounding quality on the eval form: **0/3 hits**. "Submit button" (and every
  phrasing variation: "submit", "a button", "green button"...) degenerates to
  the whole image [1,0,1262,624]. Text-ish phrases localize some wrong region.
  (`florence2-probe.json`)
- Expected in hindsight: phrase grounding was trained on natural-image
  referring expressions, not GUI elements. This is exactly why Microsoft built
  OmniParser (GUI-specific fine-tuned detection) — a general grounder does not
  transfer to screens.
- **Conclusion: not viable as a GUI grounding sidekick.** OmniParser remains
  the Microsoft entry worth measuring for pixel-lane L0 extraction (it parses
  screens into interactable elements rather than grounding phrases); it is
  complementary to, not a replacement for, the VLM coordinate sidekicks.

## Updated tier table (all measured locally unless noted)

| model | size | cost | measured quality | verdict |
|---|---|---|---|---|
| cua-s1-forms | 706K | 3.2ms/form CPU | correct on forms w/ validation layer | L1 forms specialist — in use |
| cua-s1-nano text | 855K | 4-7ms/batch CPU | **saturated/anti-correlated OOD** | not usable as general tier |
| cua-s1-4b | 4B LoRA + 9.3GB base | heavy | not measured | unjustified cost given nano result |
| Florence-2-base-ft | 231M | 850ms CPU, fragile deps | **0/3 GUI grounding** | not viable for GUI |
| Holo1.5-3B Q4_K_M | 3B | 280ms, 4.1GB VRAM | 9/9 w/ center-prompt | pixel sidekick when VRAM tight |
| UI-TARS-1.5-7B Q4_K_M | 7B | 353ms, 6.5GB VRAM | 9/9 center-accurate | default pixel sidekick |

## Microsoft OmniParser-v2.0 icon detection (positive result)

Measured after Florence-2. The YOLO icon-detection half of OmniParser
(`icon_detect/model.pt`, ultralytics in a venv, CPU-only):

- 133 ms per frame on CPU, no server, no GPU, no fragile remote code.
- On the eval-form screenshot: 4 detections, **3/3 target interactables
  covered** with correct centers — Message area conf 0.97, Submit button 0.93,
  lower-confidence boxes cover the text inputs (`omniparser-probe.json`).
- Detection is incomplete for small/low-contrast inputs (only 4 boxes for a
  denser form) but every emitted box was a real interactable — high precision,
  moderate recall at default threshold.
- **Verdict: validated as pixel-lane L0 extraction.** The pixel lane is now
  complete in evidence: OmniParser detects candidate interactable boxes from a
  screenshot (133ms CPU), a VLM sidekick (UI-TARS/Holo) supplies semantic
  grounding/labeling, and the driver acts on coordinates. The icon_caption
  (Florence-2 fine-tune) half was not measured — labeling is already covered
  better by the VLM sidekicks.
