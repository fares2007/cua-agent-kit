# VLM sidekick head-to-head — UI-TARS-1.5-7B vs Holo1.5-3B

Same screenshot (`logs/v25-form.png`, 1264x625), same three targets, same
center-prompting rule, same honest cold prefill (`cache_prompt=false`), 3 reps
each, RTX 5080 16 GB, llama-server `-ngl 99 -c 8192`. Reproduce:

```
python evals/vlm_headtohead_probe.py --llama-server D:\tools\llama-prism\win-cuda13\llama-server.exe \
  --model D:\cua-s1-models\UI-TARS-1.5-7B-GGUF\UI-TARS-1.5-7B.Q4_K_M.gguf \
  --mmproj D:\cua-s1-models\UI-TARS-1.5-7B-GGUF\UI-TARS-1.5-7B.mmproj-Q8_0.gguf \
  --screenshot ..\..\logs\v25-form.png --out evals/results/vlm-headtohead
```

(Baseline note: ~4.9 GB VRAM was already in use by other processes during the
UI-TARS run; deltas below are the marginal cost of each model.)

| | Holo1.5-3B Q4_K_M | UI-TARS-1.5-7B Q4_K_M |
|---|---|---|
| hits | 9/9 | 9/9 |
| median latency/decision | 279.9 ms | 352.8 ms |
| VRAM delta | ~4.1 GB | ~6.5 GB |
| coord quality | edge-biased without center-prompt; ~10px off with it | within ~5px of true center |
| output format | clean `(x,y)` with center-prompt | clean `(x,y)`, absolute pixels, deterministic |
| determinism at temp 0 | yes | yes — identical xy across all reps |

## Verdict

**UI-TARS-1.5-7B is the better default sidekick when VRAM allows**: center-
accurate coordinates (Submit predicted (116,331) vs box-center (111,335)),
cleaner output, only ~70 ms slower per decision. Holo1.5-3B remains the right
choice when VRAM is tight or latency-critical — it is 2.4 GB lighter and ~26%
faster, and the center-prompting rule brings its accuracy within tolerance.

Both models fit simultaneously in 16 GB only if nothing else large is loaded
(combined ~10.6 GB marginal). Evidence: `vlm-headtohead-uitars.json` in this
folder; Holo numbers in `../v2-5-small-model-cascade/vlm-sidekick-probe.json`.
