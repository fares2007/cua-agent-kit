# Cua Driver eval scorecard — 0.68.0

- Driver: `C:\Users\Work\Documents\antigravity\cua-work\cua\libs\cua-driver\rust\target\release\cua-driver.exe`
- Started: `2026-11-29T17:58:18.016024+00:00`
- Platform: `Windows-11-10.0.26200-SP0`
- MCP server: `cua-driver 0.68.0`
- Result: **3 pass / 0 fail / 0 unknown** out of 3 tasks
- Duration: 34.965 s

| Task | Status | Duration (s) | Error / evidence |
|---|---|---:|---|
| notepad-press-key-enter | pass | 13.238 | {"independent_check": "document value gained a line break after the marker"} |
| notepad-scroll-long-document | pass | 15.629 | {"changed_fraction": 0.071785, "height": 640, "independent_check": "window PNG changed after scroll", "mean_abs_delta": 8.3224, "sampled_pixels": 170496, "width": 1200} |
| paint-pixel-click-tool | pass | 5.597 | {"independent_check": "fresh UIA selected state after x/y click", "route": "accessibility", "tool": "Pencil", "x": 285.0, "y": 102.0} |

Safety notes: the harness used a private MCP stdio runtime, did not use desktop-scope input, did not request foreground delivery, and skipped tasks when a pre-existing user window or non-empty clipboard made ownership ambiguous.
