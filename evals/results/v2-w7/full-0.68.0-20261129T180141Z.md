# Cua Driver eval scorecard — 0.68.0

- Driver: `C:\Users\Work\Documents\antigravity\cua-work\cua\libs\cua-driver\rust\target\release\cua-driver.exe`
- Started: `2026-11-29T17:59:00.053501+00:00`
- Platform: `Windows-11-10.0.26200-SP0`
- MCP server: `cua-driver 0.68.0`
- Result: **12 pass / 2 fail / 2 unknown** out of 16 tasks
- Duration: 160.915 s

| Task | Status | Duration (s) | Error / evidence |
|---|---|---:|---|
| notepad-type-text-value | pass | 12.681 | {"effect": "confirmed", "independent_check": "get_window_state Document value exact match", "route": "accessibility"} |
| notepad-save-as-file | pass | 17.033 | {"bytes": 38, "independent_check": "file existed on disk with exact content"} |
| calculator-multiply-12x34 | pass | 10.674 | {"display": "Display is 408", "independent_check": "fresh UIA display row"} |
| calculator-run-steps-batch | pass | 8.422 | {"executed": 4, "independent_check": "run_steps observe output"} |
| explorer-open-temp-folder | pass | 17.402 | {"independent_check": "UIA Items View contained both file rows"} |
| window-move-resize | pass | 7.221 | {"bounds": {"height": 760, "width": 520, "x": 180, "y": 140}, "independent_check": "list_windows exact window bounds"} |
| clipboard-round-trip | unknown | 0.004 | clipboard is not empty; refusing to overwrite user clipboard content on an active machine |
| notepad-hotkey-ctrl-n | fail | 12.465 | Ctrl+N did not create a tab; hotkey error: xaml_accelerator_not_found |
| notepad-press-key-enter | pass | 13.808 | {"independent_check": "document value gained a line break after the marker"} |
| notepad-scroll-long-document | pass | 15.585 | {"changed_fraction": 0.070154, "height": 640, "independent_check": "window PNG changed after scroll", "mean_abs_delta": 8.163, "sampled_pixels": 170496, "width": 1200} |
| paint-pixel-click-tool | pass | 5.747 | {"independent_check": "fresh UIA selected state after x/y click", "route": "accessibility", "tool": "Pencil", "x": 285.0, "y": 102.0} |
| settings-navigation-read | unknown | 0.020 | settings already has a window; refusing to drive a pre-existing window |
| browser-form-submit | pass | 6.771 | {"independent_check": "fresh semantic_v2 snapshot contained exact result text"} |
| multi-window-list | pass | 9.246 | {"calculator": true, "independent_check": "list_windows exact ids for both owning pids", "paint": true} |
| verify-state-window-bounds | fail | 10.197 | verify_state window bounds returned unsatisfied |
| verify-state-document-value | pass | 13.121 | {"verify_state_status": "satisfied"} |

Safety notes: the harness used a private MCP stdio runtime, did not use desktop-scope input, did not request foreground delivery, and skipped tasks when a pre-existing user window or non-empty clipboard made ownership ambiguous.
