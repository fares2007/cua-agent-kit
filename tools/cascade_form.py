"""cascade_form — fill a web form through the small-model cascade, not frontier tokens.

One invocable tool implementing the validated V2-5/V2-6 architecture:
L0 agent-browser extraction -> L1 cua-s1-forms batch scoring (CPU milliseconds)
-> deterministic validation (entity-consumption audit, post-fill re-observation,
submit gating) -> structured escalation output the calling agent answers compactly.

Typical agent usage:

  # phase 1: do everything cheap, report what needs a frontier decision
  python tools/cascade_form.py --url http://localhost/form.html \
    --entities '{"First name":"Maya","Last name":"Okafor"}' \
    --session myform --keep-open

  # phase 2 (only if status is needs-resolution): answer the compact escalation
  # payloads yourself, then resume the SAME browser session:
  python tools/cascade_form.py --session myform --resume \
    --resolutions '{"Surname":"Last name"}' --submit

Exit status is always 0 for a completed run; read the JSON report. Never
submits with unresolved escalations: worst case is safe non-submission.
Requires: agent-browser installed in --node-root, cua-s1 checkpoint, torch.
"""
import argparse, json, re, subprocess, sys, time
from pathlib import Path

SNAP_RE = re.compile(r'\s*- (textbox|button|checkbox) "([^"]+)" \[([^\]]*?)(?:, )?ref=(e\d+)\](?::\s*(.*))?$')

def ab(node_root, args, session):
    cli = Path(node_root) / "node_modules/agent-browser/bin/agent-browser.js"
    cp = subprocess.run(["node", str(cli)] + args + ["--session", session], capture_output=True, text=True, timeout=30)
    if cp.returncode:
        raise RuntimeError((cp.stderr + cp.stdout).strip()[:500])
    return cp.stdout

def parse_snapshot(text):
    rows = []
    for line in text.splitlines():
        m = SNAP_RE.match(line)
        if not m:
            continue
        role, label, flags, ref, value = m.groups()
        rows.append({"role": role, "label": label, "ref": ref,
                     "checked": "checked=true" in (flags or ""), "value": value or ""})
    return rows

def load_scorer(cua_s1_src, checkpoint):
    sys.path.insert(0, str(Path(cua_s1_src).resolve()))
    import torch
    from cua_s1.model import load_checkpoint
    model, collator, config = load_checkpoint(checkpoint, "cpu")
    return torch, model, collator

def score_all(torch, model, collator, schema, title, candidates, entities):
    from cua_s1.model import ChoiceExample
    options = tuple(schema.render_options(entities))
    rows = []
    for c in candidates:
        role = {"textbox": "Edit", "button": "Button", "checkbox": "CheckBox"}[c["role"]]
        element = schema.Element(role, c["label"], c["value"], checked=(c["checked"] if role == "CheckBox" else None))
        rows.append(ChoiceExample(schema.render_context(title, element), options, 0))
    started = time.perf_counter()
    with torch.inference_mode():
        probs = model(collator(rows)).softmax(-1)
    infer_ms = (time.perf_counter() - started) * 1000
    decisions = []
    for c, p in zip(candidates, probs):
        ix = int(p.argmax())
        action, ent = schema.decode(ix, entities)
        decisions.append({"ref": c["ref"], "role": c["role"], "label": c["label"],
                          "action": action, "entity_index": ent, "confidence": round(float(p[ix]), 4)})
    return decisions, round(infer_ms, 2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="open this URL (phase 1)")
    ap.add_argument("--entities", help="JSON object of document labels to values")
    ap.add_argument("--resolutions", help="JSON object mapping empty field labels to entity labels")
    ap.add_argument("--session", required=True, help="agent-browser session name; reuse across phases")
    ap.add_argument("--resume", action="store_true", help="do not open/navigate; act in the existing session")
    ap.add_argument("--submit", action="store_true", help="allow the submit click when no escalations remain")
    ap.add_argument("--keep-open", action="store_true", help="leave the browser session open for a later --resume")
    ap.add_argument("--verify-text", help="exact text expected in the page after submit")
    ap.add_argument("--title", default="Form", help="form title for scorer context; a neutral title is fine")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--node-root", default=r"D:\cua-browser-lanes")
    ap.add_argument("--cua-s1-src", default=r"C:\Users\Work\Documents\antigravity\cua-work\cua\libs\cua-s1\python\src")
    ap.add_argument("--checkpoint", default=r"D:\cua-s1-models\cua-s1-forms\cua-s1-forms.safetensors")
    args = ap.parse_args()
    report = {"status": "error", "session": args.session}
    try:
        if not args.resume:
            if not args.url:
                raise SystemExit("phase 1 requires --url")
            ab(args.node_root, ["open", args.url], args.session)
        entities_raw = json.loads(args.entities) if args.entities else {}
        resolutions = json.loads(args.resolutions) if args.resolutions else {}
        sys.path.insert(0, str(Path(args.cua_s1_src).resolve()))
        import cua_s1.schema as schema
        from cua_s1.schema import Entity
        torch, model, collator = load_scorer(args.cua_s1_src, args.checkpoint)
        entities = [Entity(k, v) for k, v in entities_raw.items()]
        started = time.monotonic()
        snap = ab(args.node_root, ["snapshot", "-i"], args.session)
        candidates = parse_snapshot(snap)
        executed, consumed = [], set()
        decisions, infer_ms = ([] , 0)
        if entities:
            decisions, infer_ms = score_all(torch, model, collator, schema, args.title, candidates, entities)
            order = sorted((d for d in decisions if d["action"] != "skip" and d["confidence"] >= args.threshold),
                           key=lambda d: {"fill": 0, "check": 1, "click": 2}.get(d["action"], 9))
            for d in order:
                if d["action"] == "fill" and d["entity_index"] is not None:
                    ab(args.node_root, ["fill", "@" + d["ref"], entities[d["entity_index"]].value], args.session)
                    consumed.add(d["entity_index"])
                    executed.append({"action": "fill", "label": d["label"], "entity": entities[d["entity_index"]].label, "confidence": d["confidence"]})
                elif d["action"] == "check":
                    row = next((r for r in parse_snapshot(ab(args.node_root, ["snapshot", "-i"], args.session)) if r["ref"] == d["ref"]), None)
                    if row and not row["checked"]:
                        ab(args.node_root, ["click", "@" + d["ref"]], args.session)
                        executed.append({"action": "check", "label": d["label"], "confidence": d["confidence"]})
        # resolution phase: apply agent-provided pairings
        resolved = []
        if resolutions:
            midrows = parse_snapshot(ab(args.node_root, ["snapshot", "-i"], args.session))
            label_to_entity = {e.label: i for i, e in enumerate(entities)}
            for field_label, entity_label in resolutions.items():
                row = next((r for r in midrows if r["label"] == field_label), None)
                ent_idx = label_to_entity.get(entity_label)
                if row and ent_idx is not None and not row["value"]:
                    ab(args.node_root, ["fill", "@" + row["ref"], entities[ent_idx].value], args.session)
                    consumed.add(ent_idx)
                    resolved.append({"label": field_label, "entity": entity_label})
        # validation: coverage audit + post-fill verification.
        # an entity is covered when a fill consumed it this run OR some field
        # already holds its exact value (the resume case), so re-running never
        # re-escalates work a previous phase completed.
        postrows = parse_snapshot(ab(args.node_root, ["snapshot", "-i"], args.session))
        present_values = {r["value"] for r in postrows if r["role"] == "textbox" and r["value"]}
        empty_fields = [r["label"] for r in postrows if r["role"] == "textbox" and not r["value"]]
        uncovered = [entities[i].label for i in range(len(entities))
                     if i not in consumed and entities[i].value not in present_values]
        escalations = []
        resolutions_given = args.resolutions is not None
        if uncovered and empty_fields and entities and not resolutions_given:
            escalations.append({"kind": "pairing", "question": "Which empty fields, if any, should receive these uncovered entities? Answer with --resolutions (possibly '{}') ; fields that should stay empty need no entry.",
                                 "empty_fields": empty_fields, "uncovered_entities": uncovered})
        fill_audit = []
        for x in [e for e in executed if e["action"] == "fill"] + [dict(r, action="fill") for r in resolved]:
            ent = next((e for e in entities if e.label == x["entity"]), None)
            row = next((r for r in postrows if r["label"] == x["label"]), None)
            fill_audit.append({"label": x["label"], "verified": bool(row and ent and row["value"] == ent.value)})
        # submit gating
        submitted = False
        verification = None
        if args.submit and not escalations and entities:
            click_decision = next((d for d in decisions if d["action"] == "click" and "submit" in d["label"].casefold()), None)
            if click_decision:
                row = next((r for r in postrows if r["label"] == click_decision["label"]), None)
                if row:
                    ab(args.node_root, ["click", "@" + row["ref"]], args.session)
                    submitted = True
        if submitted or args.verify_text:
            final = ab(args.node_root, ["snapshot"], args.session)
            verification = {"verify_text": args.verify_text, "found": bool(args.verify_text and args.verify_text in final)}
        report = {
            "status": "needs-resolution" if escalations else ("complete" if (submitted or not args.submit) else "incomplete"),
            "session": args.session,
            "candidates": len(candidates),
            "inference_ms": infer_ms,
            "executed": executed,
            "resolved": resolved,
            "fill_audit": fill_audit,
            "escalations": escalations,
            "submitted": submitted,
            "verification": verification,
            "duration_s": round(time.monotonic() - started, 2),
            "hint": "re-run with --resume --session %s --resolutions '{...}' --submit" % args.session if escalations else "",
        }
    except Exception as exc:
        report = {"status": "error", "error": f"{type(exc).__name__}: {str(exc)[:400]}", "session": args.session}
    if not args.keep_open and not report.get("escalations"):
        try: ab(args.node_root, ["close"], args.session)
        except Exception: pass
    print(json.dumps(report, indent=1))

if __name__ == "__main__":
    main()
