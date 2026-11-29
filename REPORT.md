# REPORT — cua-agent-kit build

Date: 2026-11-29  
Target driver: official cua-driver 0.68.0 on Windows 11  
Repository: local only; no GitHub repository was created and nothing was pushed.

## Delivered

- `README.md` — positioning, quickstart, config shape, eval instructions, safety rules, factual comparison with nearby computer-use MCP projects, and honest limitations.
- `LICENSE` — MIT license, with upstream Cua adaptation attribution.
- `install.ps1` — Windows PowerShell installer with official-installer fallback, absolute driver resolution, dry-run, backups, non-clobbering JSON/TOML merges, idempotence, skill/rules copying, and manual Devin instructions.
- `install.sh` — macOS/Linux shell installer with the same behavior; its JSON/TOML merge implementation uses `python3`.
- `skills/cua-computer-use/` — concise skill plus references for workflow, Windows, browser automation, and runtime/session ownership.
- `rules/AGENTS.md` — pasteable rules snippet for agents.
- `evals/run.py`, `evals/cua_mcp.py`, `evals/pngdiff.py`, `evals/fixtures/form.html` — dependency-free Python GUI eval harness using a private MCP stdio runtime.
- `evals/results/baseline-0.68.0.md` and `.json` — committed baseline.
- `tests/test_installers.py` — installer merge/idempotence/dry-run tests and harness static tests.
- `.github/workflows/ci.yml` — Windows compile/lint/unit/PowerShell checks plus an Ubuntu shell-installer merge/idempotence job.
- `ruff.toml`, `.gitignore`.

## Commits

- `f187a4a` — `feat: add cua agent kit installer, skill, and eval harness`
- `f5fb1d5` — `fix: harden shell installer idempotence checks`
- `4dcfff1` — `test: record cua-driver 0.68.0 windows baseline`

## Exact validation commands and counts

All commands were run from the repository root unless noted.

### Python compile

```bash
"C:/Program Files/Python313/python.exe" -m py_compile evals/cua_mcp.py evals/pngdiff.py evals/run.py tests/test_installers.py
```

Result: exit 0.

### Ruff

```bash
uvx ruff check evals tests
uvx ruff format --check evals tests
```

Results copied from output:

- `All checks passed!`
- `5 files already formatted`

Both commands exited 0.

### Unit/installer tests

```bash
"C:/Program Files/Python313/python.exe" tests/test_installers.py
```

Result copied from output:

```text
Ran 4 tests in 4.393s
OK
```

Covered:

- PowerShell dry-run writes zero files in a temporary `USERPROFILE`/`HOME`;
- JSON merge preserves an unrelated MCP server;
- Codex TOML receives exactly one `cua-driver` section;
- Claude/Cursor entries use `args:["mcp"]` and stdio type where appropriate;
- skill and Cursor rule files are copied;
- a second run is idempotent and does not create another backup;
- eval inventory has at least 15 unique tasks (16 currently);
- shell installer has the expected dry-run/merge shape.

### Shell/PowerShell syntax

```bash
bash -n install.sh
```

Result: exit 0.

PowerShell parser smoke using `System.Management.Automation.PSParser` against `install.ps1`: exit 0.

The shell installer merge path is also covered by the Ubuntu CI job, but that CI job has not run because this is a local-only repository with no GitHub remote.

### Baseline eval

```bash
uv run evals/run.py --output-dir evals/results
```

Result copied from output:

```text
json: evals\results\0.68.0-20261129T114724Z.json
markdown: evals\results\0.68.0-20261129T114724Z.md
summary: 8 pass / 6 fail / 2 unknown of 16
EXIT:1
```

The nonzero exit is intentional when any measured task fails. The committed copies are:

- `evals/results/baseline-0.68.0.md`
- `evals/results/baseline-0.68.0.json`

## Baseline interpretation

Passed (8):

1. Notepad new tab + type + fresh UIA Document value exact match.
2. Notepad Save As wrote the exact file content to disk.
3. Calculator `12 × 34` direct clicks produced `Display is 408`.
4. Calculator four-click `run_steps` batch executed all steps and observed `Display is 56`.
5. Explorer opened a temporary folder and exposed both temp file rows in UIA.
6. Window move/resize matched `list_windows` bounds exactly within tolerance.
7. Isolated browser form fill/submit produced exact result text in a fresh `semantic_v2` snapshot.
8. `list_windows` showed exact harness-owned Calculator and Paint window IDs.

Unknown (2), deliberately safe on this active machine:

1. Clipboard round-trip — skipped because the clipboard was not empty; the harness refuses to overwrite user clipboard content.
2. Settings navigation — skipped because the user already had a Settings window; the harness refuses to confuse or mutate pre-existing windows.

Failed (6), recorded honestly as driver/platform capability evidence:

1. Notepad Ctrl+N — `hotkey` returned `tool_invocation_failed` and no tab was created.
2. Notepad Return — `press_key` did not append a newline after a ValuePattern write.
3. Notepad long-document scroll — before/after window PNGs were byte-equivalent in the sampled comparison (`mean_abs_delta: 0.0`, `changed_fraction: 0.0`).
4. Paint x/y pixel click on the Pencil tool did not produce a fresh UIA `selected:true` state.
5. `verify_state` window-bounds predicate returned `unsatisfied` even though the independent `list_windows` move/resize check passed.
6. `verify_state` Document value predicate returned `unknown` with `untrusted_source`.

These failures are not hidden or treated as passes. Some may reflect driver limitations; the Paint item may also depend on Paint's tool semantics and deserves a future follow-up with a different tool/control.

## Operational findings baked into the kit

- A direct one-shot `cua-driver call` against the pre-existing shared daemon reported a contract mismatch (`daemon contract 0.8.0` versus SDK `0.9.0`). The harness therefore uses a persistent private `cua-driver mcp` stdio runtime, which initialized as `cua-driver 0.68.0`. The shared daemon was not stopped or restarted.
- UWP apps can expose separate outer `ApplicationFrameHost` and inner app/CoreWindow HWNDs. Launch-returned `(pid, window_id)` must be proven with `get_window_state`; `list_windows` app attribution alone is insufficient.
- Calculator/Notepad/Paint cleanup needed normal close paths plus an exact-window screenshot-space caption close fallback. Post-baseline audit found no harness Calculator or Paint windows left open.
- Win11 Notepad is single-instance/restoring. The harness diffs window IDs, validates one initial blank tab, clicks Add New Tab and verifies the count increase before typing, then closes only that harness window.
- Explorer may reuse an existing process; the harness diffs window IDs and refuses ownership ambiguity.
- Browser evaluation used a driver-owned isolated Chromium profile rather than the user's Edge/profile. This is a deliberate safety substitution. `end_session` closed the browser.
- Devin MCP config was not written automatically. The installer prints manual instructions because the schema could not be verified without using/installing the Devin CLI, which this task explicitly prohibited.
- The user's real agent configuration files were never modified. Installer tests used temporary `HOME`/`USERPROFILE` values.

## Cleanup audit

After the baseline, exact-window enumeration showed:

- Calculator: no windows.
- Paint: no windows.
- Explorer: only the pre-existing `Program Manager` pseudo-window.
- Notepad: the same two pre-existing/user windows that existed before the baseline (`197208` and `263600`). No new harness Notepad window remained.
- Settings: the pre-existing user Settings window remained untouched.

Temporary eval directories/files are created with `tempfile.TemporaryDirectory` and deleted. Save-as files, PNG evidence files, Explorer fixture files, and browser sessions are removed/ended by task cleanup.

## Known limitations / follow-ups

- The shell installer path was statically validated and CI coverage was added, but its Ubuntu CI job could not be executed locally on this Windows machine.
- Clipboard coverage will usually remain `unknown` on active machines unless the clipboard is empty; there is no safe way to preserve and restore arbitrary rich clipboard contents without reading potentially sensitive data.
- Scroll verification is visual because Notepad's UIA Document value contains off-screen text and therefore cannot prove viewport movement.
- `verify_state` behavior needs upstream investigation: window bounds were independently correct but the predicate was `unsatisfied`; Document values were directly readable but the predicate was `unknown/untrusted_source`.
- Paint pixel clicking should be investigated with multiple tools and coordinate routes to separate app semantics from driver hit-testing behavior.
- No public repository/issue/PR was created, per instruction.
