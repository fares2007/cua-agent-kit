# V2-7 — independent-agent evaluation (GPT-6.2-sol via Codex CLI)

A fresh Codex CLI agent (model `gpt-6.2-sol`), given only the kit's
cua-computer-use skill as `AGENTS.md` plus the cua-driver MCP server wired in
`~/.codex/config.toml`, was asked to perform Paint/Notepad tasks using ONLY
this framework and write honest feedback. No coaching beyond the skill doc.

## Result: 6/10 usability, precise gaps — most fixed same-day in the skill

Passed: Paint launch by AUMID, skeleton/drill reads (measured: skeleton
7,690B/32 elements vs drill 1,756B/6 elements — the drill supplied the
actionable token), Pencil selection, Notepad type + screenshot-free
verify_state exact-value assertion, menu-based cleanup of owned windows.

Failed/friction and what was done about it:

1. **Background drag/click on the Paint canvas leaves no stroke** (reported
   delivered, effect unverifiable, verification blank). The driver already
   ships the escalation path (`delivery_mode:"foreground"` on mouse tools)
   but the skill never taught the ladder — the agent even believed foreground
   was off-limits. Fixed in the skill: explicit mouse escalation ladder with
   authorization conditions and a "never retry verified-ineffective delivery"
   rule. The deeper driver gap (background drag could detect/report
   `background_unavailable` instead of posting into the void) is a real
   driver-level follow-up, documented here.
2. **Core loop omitted the skeleton→drill sequence**; drill refs were learned
   from responses not docs. Fixed in the skill (step 2 rewritten).
3. **`unverifiable` semantics confused** — top-level unverifiable vs attached
   observation showing success. Fixed in the skill (step 5 interpretation
   rules: confirm cheaply, never double-fire stateful actions).
4. **Launch PID vs window-owner PID differ** (Notepad). Fixed in the skill
   (window identity rule).
5. **Title-bar Close via PostMessage ineffective**; menus worked. Fixed in
   the skill (closing guidance).
6. Schema text claims get_window_state always returns a screenshot although
   include_screenshot:false works — driver schema-string follow-up,
   documented in the skill meanwhile.

Artifacts: `FEEDBACK.md` (verbatim), `prompt.txt`, `skill-version-used.md`.
Reproduce: `codex exec -m gpt-6.2-sol -s danger-full-access` in a scratch dir
with the skill as AGENTS.md and the prompt as input.

## What this validates

The framework is genuinely usable by an uncoached frontier agent: it read the
skill, used progressive disclosure correctly on first contact, recovered
through structured refusals, verified without pixels, and cleaned up. The
6/10 is honest pre-fix scoring dominated by the mouse-input ladder gap; the
skill now carries that knowledge. Remaining driver-level follow-ups:
background-ineffectiveness detection for canvas mouse input, and the stale
screenshot schema string.
