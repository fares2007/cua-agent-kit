# Cua Driver eval scorecard — 0.68.0

- Driver: `C:\Users\Work\Documents\antigravity\cua-work\dist\cua-driver-0.68.0-cua-plus.exe`
- Started: `2026-11-29T20:28:27.233144+00:00`
- Platform: `Windows-11-10.0.26200-SP0`
- MCP server: `cua-driver 0.68.0`
- Result: **14 pass / 0 fail / 2 unknown** out of 16 tasks
- Duration: 158.045 s

| Task | Status | Duration (s) | Error / evidence |
|---|---|---:|---|
| notepad-type-text-value | pass | 12.506 | {"effect": "confirmed", "independent_check": "get_window_state Document value exact match", "route": "accessibility"} |
| notepad-save-as-file | pass | 16.393 | {"bytes": 38, "independent_check": "file existed on disk with exact content"} |
| calculator-multiply-12x34 | pass | 10.402 | {"display": "Display is 408", "independent_check": "fresh UIA display row"} |
| calculator-run-steps-batch | pass | 8.480 | {"executed": 4, "independent_check": "run_steps observe output"} |
| explorer-open-temp-folder | pass | 17.420 | {"independent_check": "UIA Items View contained both file rows"} |
| window-move-resize | pass | 7.213 | {"bounds": {"height": 760, "width": 520, "x": 180, "y": 140}, "independent_check": "list_windows exact window bounds"} |
| clipboard-round-trip | unknown | 0.003 | clipboard is not empty; refusing to overwrite user clipboard content on an active machine |
| notepad-hotkey-ctrl-n | pass | 15.142 | {"foreground_escalation": false, "tab_count_after": 3, "tab_count_before": 2} |
| notepad-press-key-enter | pass | 13.740 | {"independent_check": "document value gained a line break after the marker"} |
| notepad-scroll-long-document | pass | 15.437 | {"changed_fraction": 0.065996, "height": 640, "independent_check": "window PNG changed after scroll", "mean_abs_delta": 6.7835, "sampled_pixels": 170496, "width": 1200} |
| paint-pixel-click-tool | pass | 5.739 | {"independent_check": "fresh UIA selected state after x/y click", "route": "accessibility", "tool": "Pencil", "x": 188.5, "y": 68.5} |
| settings-navigation-read | unknown | 0.016 | settings already has a window; refusing to drive a pre-existing window |
| browser-form-submit | pass | 6.164 | {"independent_check": "fresh semantic_v2 snapshot contained exact result text"} |
| multi-window-list | pass | 9.418 | {"calculator": true, "independent_check": "list_windows exact ids for both owning pids", "paint": true} |
| verify-state-window-bounds | pass | 6.139 | {"verify_state_status": "satisfied"} |
| verify-state-document-value | pass | 13.331 | {"verify_state_status": "satisfied"} |

Safety notes: the harness used a private MCP stdio runtime, did not use desktop-scope input, did not request foreground delivery, and skipped tasks when a pre-existing user window or non-empty clipboard made ownership ambiguous.
