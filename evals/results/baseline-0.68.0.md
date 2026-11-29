# Cua Driver eval scorecard — 0.68.0

- Driver: `C:\Users\Work\AppData\Local\Programs\Cua\cua-driver\bin\cua-driver.EXE`
- Started: `2026-11-29T11:44:38.924817+00:00`
- Platform: `Windows-11-10.0.26200-SP0`
- MCP server: `cua-driver 0.68.0`
- Result: **8 pass / 6 fail / 2 unknown** out of 16 tasks
- Duration: 165.953 s

| Task | Status | Duration (s) | Error / evidence |
|---|---|---:|---|
| notepad-type-text-value | pass | 12.438 | {"effect": "confirmed", "independent_check": "get_window_state Document value exact match", "route": "accessibility"} |
| notepad-save-as-file | pass | 16.187 | {"bytes": 38, "independent_check": "file existed on disk with exact content"} |
| calculator-multiply-12x34 | pass | 10.391 | {"display": "Display is 408", "independent_check": "fresh UIA display row"} |
| calculator-run-steps-batch | pass | 8.453 | {"executed": 4, "independent_check": "run_steps observe output"} |
| explorer-open-temp-folder | pass | 17.359 | {"independent_check": "UIA Items View contained both file rows"} |
| window-move-resize | pass | 7.000 | {"bounds": {"height": 760, "width": 520, "x": 180, "y": 140}, "independent_check": "list_windows exact window bounds"} |
| clipboard-round-trip | unknown | 0.000 | clipboard is not empty; refusing to overwrite user clipboard content on an active machine |
| notepad-hotkey-ctrl-n | fail | 12.750 | Ctrl+N did not create a tab; hotkey error: tool_invocation_failed |
| notepad-press-key-enter | fail | 14.641 | Return key did not append a newline to the document value |
| notepad-scroll-long-document | fail | 15.453 | screenshot did not change after scroll: {'width': 1200, 'height': 640, 'sampled_pixels': 170496, 'mean_abs_delta': 0.0, 'changed_fraction': 0.0} |
| paint-pixel-click-tool | fail | 5.687 | pixel click did not select the Pencil tool |
| settings-navigation-read | unknown | 0.016 | settings already has a window; refusing to drive a pre-existing window |
| browser-form-submit | pass | 7.578 | {"independent_check": "fresh semantic_v2 snapshot contained exact result text"} |
| multi-window-list | pass | 9.688 | {"calculator": true, "independent_check": "list_windows exact ids for both owning pids", "paint": true} |
| verify-state-window-bounds | fail | 10.172 | verify_state window bounds returned unsatisfied |
| verify-state-document-value | fail | 17.625 | verify_state Document value returned unknown untrusted_source |

Safety notes: the harness used a private MCP stdio runtime, did not use desktop-scope input, did not request foreground delivery, and skipped tasks when a pre-existing user window or non-empty clipboard made ownership ambiguous.
