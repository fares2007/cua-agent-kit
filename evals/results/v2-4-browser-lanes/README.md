# V2-4 browser-lane bake-off

Date: 2026-11-29
Task: same local HTML form fill/submit outcome used by `browser-form-submit`
Runs: 3 per executable lane

| Lane | Passes | Median duration | Median snapshot bytes | Notes |
|---|---:|---:|---:|---|
| cua-driver typed browser | 3/3 | 6.565 s | 4,785 | exact OS-window/profile integration; visible isolated browser; 13 tool calls |
| Playwright MCP 0.0.86 | 3/3 | 1.388 s | 924 | fast MCP-native DOM lane; headed/visible OS binding not part of lane |
| agent-browser 0.43.0 CLI | 3/3 | 1.673 s | 534 | fastest-to-read compact agent refs; same call count; CLI and stdio MCP modes |
| Stagehand 4.x primitives | blocked | — | — | no local/cloud LLM credential or endpoint; `act`/`observe`/`extract` require a model |

## Decision

**Winner for DOM/page work: agent-browser.** Playwright MCP was slightly faster in this small form test, but agent-browser produced 42% smaller snapshots than Playwright MCP and 89% smaller than cua-driver while keeping the same semantic ref/action workflow and perfect success. It is explicitly designed for coding agents, supports isolated named sessions, compact `@eN` refs, CLI use, and a stdio MCP server (`agent-browser mcp`). Token efficiency matters more than the sub-second median difference for agent use.

**Do not replace cua-driver.** cua-driver remains the authoritative lane when exact native window identity, visible rendering, browser chrome, permission prompts, downloads UI, occlusion, or hybrid GUI verification matters. The correct routing is:

1. application/page API or agent-browser for DOM-only page mutations;
2. Playwright MCP as a strong MCP-native fallback when agent-browser is unavailable;
3. cua-driver typed browser tools for exact-window/hybrid verification and browser UI outside the DOM;
4. desktop CU only for surfaces the browser lanes cannot represent.

## Caveats

This is one simple local form on one Windows host. It does not measure complex SPA navigation, auth, shadow DOM, iframes, downloads, CAPTCHA/permission surfaces, large DOM scaling, or long-running stability. Stagehand was not benchmarked because no model credential/endpoint exists on this host; do not treat the blocked row as a failure of Stagehand.

Evidence: `browser-lane-bakeoff.json` and `bakeoff-output.log`. Runner: `../../browser_lane_bakeoff.py`. External npm versions were pinned: `@playwright/mcp@0.0.86`, `agent-browser@0.43.0`, `@browserbasehq/stagehand@4.4.0`.
