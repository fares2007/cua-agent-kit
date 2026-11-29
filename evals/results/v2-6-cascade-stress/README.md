# V2-6 cascade stress test — validation layer proof

Date: 2026-11-30
Follow-up to V2-5: the first cascade proof used one trivially in-distribution 3-element form. This proof uses a realistic 13-candidate stress form (`../../fixtures/stress-form.html`) designed to break the tiny scorer: synonym labels (Given name, Surname, E-mail, Telephone, City / Town), fields with no matching entity (Employer), out-of-catalogue fields (Favorite color), optional training distractors (How did you hear about us?), required vs optional checkboxes, and distractor buttons (Cancel, Reset), plus one distractor entity (ZIP) with no matching field.

## Why the validation layer exists (offline finding)

Before going live, the scorer was probed offline on this exact layout: **12/13 correct, and the one error is the worst kind — a confident wrong skip**. "Surname" scored skip at 0.927 confidence when it should fill from the "Last name" entity. No confidence threshold catches a 0.928-confident error. Worse, the error is context-sensitive: the same field/entity pair scores fill at 0.992 when the form title is "Form" instead of "Registration stress form". A tiny byte-level scorer is a proposal generator, not an oracle — the cascade must validate deterministically.

## The three validation rules (implemented in `../../cascade_stress_proof.py`)

- **V1 entity-consumption audit**: after scoring/executing, if any supplied entity was not consumed by a fill while empty text fields remain, escalate the pairing question (compact payload: empty field labels + unconsumed entity labels) instead of submitting incomplete data.
- **V2 post-fill re-observation**: re-read the snapshot after filling; every filled field must actually hold the entity value.
- **V3 submit gating**: the submit click never executes while unresolved escalations exist. Worst case becomes safe non-submission, never silent corrupt submission.

## Live results — 3/3 pass, exact verification

| Metric | Value |
|---|---|
| Scorer raw accuracy | 12/13 (Surname confident-skip reproduced live every run) |
| V1 escalation fired correctly | yes, every run: `{empty_fields: [Surname, Employer, Favorite color, How did you hear...], unconsumed_entities: [Last name, ZIP]}` |
| End-to-end exact pass | 3/3 after escalation resolution |
| Scorer inference (13 elements, one batch) | **8.65 ms median on CPU** |
| Frontier-visible bytes | **250 median** |
| Direct-loop baseline (same task, `direct-baseline.json`) | **2,137 bytes** |
| **Frontier token reduction** | **88.3%** |

The 88% figure matches the external agent-desktop claims (78–96%), now measured end-to-end on this kit's own harness. Even the pessimistic reading is strong: the cascade's frontier cost includes the escalation payload, the task spec, and the final report — everything the frontier actually sees.

## Honest scope and caveats

- Escalation resolution is **simulated** with the declared ground-truth mapping (`Surname → Last name`); the escalation payload bytes are counted in the frontier cost, but resolution correctness is the frontier model's job and no frontier LLM exists on this host. Documented the same way Stagehand was in V2-4: mechanism proven, downstream consumer not.
- The safe-block path (submit refused when escalation is unresolved) is implemented in V3 and exercised logically on every run (`unresolved == 0` gate); it was not separately demonstrated with a failing resolution because the simulated resolver always resolves.
- One form, one host, one model. cua-s1-forms remains narrow by design; the validation layer is what makes that narrowness safe to exploit.
- The V1 rule can produce false-positive escalations when entities legitimately have no matching field (ZIP here) — the escalation payload includes both sides so the frontier resolves it in one cheap query. That is the intended cost shape: batch ambiguity into one small ask instead of paying full snapshots.

## Token economics, updated

| Component | Bytes to frontier | Cost to machine |
|---|---:|---:|
| Direct loop (13-candidate form) | 2,137 | — |
| Cascade total | **250** | 8.65 ms CPU + ~3 KB scorer bytes |
| — task spec | 92 | — |
| — V1 escalation payload | ~130 | — |
| — final report | ~28 | — |
