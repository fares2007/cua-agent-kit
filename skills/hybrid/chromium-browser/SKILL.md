---
name: hybrid-chromium-browser
description: Use when operating Chrome/Edge/Brave/Chromium through both cua-driver window/browser tools and a page-aware native channel such as typed browser state/actions or a supported DevTools-based automation product. Covers exact target binding, DOM/visible cross-verification, and high-privilege CDP safety.
metadata:
  app_id: chromium-browser
  native_channel_type: browser-automation-and-cdp-family
  validation: live-bakeoff-local-form
  platforms: windows-macos-linux
---

# Hybrid Chromium-family browser

Browser automation has three overlapping channels: ordinary desktop CU, cua-driver's typed browser tools, and page-debugging/automation protocols. Use the most precise least-privileged channel available. Raw CDP is powerful, high-privilege, and explicitly not treated by Google as a stable public embeddable Chrome API.

## Scope and ownership

Never attach to an authenticated browser profile merely to probe it. CDP/page debugging can expose cookies, storage, authenticated pages, and user data. Prefer a fresh isolated/owned profile for automation. If the task requires the user's existing session, explicit authorization and careful scope are mandatory.

## Channels

### CU window channel: cua-driver desktop

- Exact browser window `(pid, window_id)`, browser chrome, permission prompts, downloads UI, dialogs, captive/login surfaces, extensions, and visual rendering.
- Desktop CU cannot reliably prove DOM control state or page semantics.

### cua-driver typed browser channel

Documented flow:

1. `browser_prepare` when needed.
2. Bind exact `(pid, window_id)` with `get_browser_state`.
3. Use typed browser actions (`browser_navigate`, `browser_click`, `browser_type`, `browser_pointer`, dialogs/download tools where exposed).
4. Re-read fresh `get_browser_state`; do not reuse remembered refs or substitute raw CDP target IDs.

This is the preferred cua-driver browser route because it is target-bound and integrated with the CU window identity. For DOM-only mutations, the V2-4 bake-off winner is agent-browser: 3/3 passes, 1.673 s median, 534-byte median snapshots versus Playwright MCP at 1.388 s/924 bytes and cua-driver at 6.565 s/4,785 bytes. Use agent-browser first when it is installed and the task is purely page/DOM work; use cua-driver when exact OS-window identity or visible browser chrome/presentation matters.

### DevTools/CDP-family channel

Supported products/libraries include Chrome DevTools for agents, Puppeteer, and ChromeDriver. They provide DOM/target/navigation control and inspection. Raw CDP can do more but should be treated as high privilege and version-sensitive.

Useful semantic evidence:

- exact URL/target/title;
- DOM value/checked/disabled/text state;
- network/navigation completion where supported;
- console/page errors when authorized;
- screenshots tied to a page target (still not the same as the user's OS-level window).

## Capability map

| Capability | Page-aware/CDP family | CU window | Preferred | Evidence/status |
|---|---:|---:|---|---|
| DOM value/click/type/navigation | yes | imprecise | page-aware | docs/current cua browser docs |
| Exact tab/target identity | yes | partial | page-aware | bind to `(pid,window_id)` too |
| Browser chrome/dialog/permission prompt | no/limited | yes | CU | chrome outside DOM |
| Visual rendering truth | page screenshot possible | yes | CU for user-visible window | cross-check when needed |
| Downloads/file chooser | specialized support varies | yes | case-by-case | validate |
| Cookies/storage/authenticated state | accessible/high privilege | no | avoid unless explicitly required | security-sensitive |
| Extensions/devtools surfaces | limited | yes | CU | case-by-case |

Explicit native/page-aware cannot-do/not-proven:

- cannot prove OS-level window focus/occlusion or browser chrome state;
- may expose authenticated user data; not safe as an unscoped probe;
- raw target IDs/refs are not portable across cua-driver calls; use fresh state.

Explicit CU cannot-do/not-proven:

- cannot prove DOM values, hidden form state, navigation completion, or page errors;
- accessibility trees can be sparse/truncated/stale in web content.

## Verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| Page-aware click/type | DOM value/checked/text/navigation state | CU exact-window screenshot/state | wrong tab/target, occlusion, browser modal, stale ref |
| Browser navigation | URL/navigation result/DOM ready state | CU visible page/browser chrome/no interstitial | wrong target, navigation blocked, captive/login surface |
| CU browser-chrome action | fresh CU state | page-aware URL/target state | chrome action did not affect intended tab |
| Download action | page/browser download state | filesystem evidence + CU download prompt if visible | download blocked or wrong path |

## Worked flow skeletons

1. **Form fill:** bind exact window+target -> DOM/type fill -> read DOM values -> CU screenshot shows visible field values/no browser modal.
2. **Navigation:** navigate through page-aware tool -> read URL and key DOM text -> CU verifies exact window displays that page and no certificate/captive prompt.
3. **Permission prompt:** page state indicates waiting/failure -> CU inspects browser permission prompt -> user-approved action -> page-aware verifies resulting state.
4. **Download:** trigger in owned test page/profile -> monitor page/browser download state -> verify output file path/size -> CU catches browser-level warning.

## Safety notes

- Prefer cua-driver typed browser tools or supported products over hand-rolled raw CDP.
- Do not print cookies, tokens, storage, credentials, page secrets, or authenticated data.
- Do not bypass CAPTCHA, anti-bot, payment, login, or permission surfaces.
- Use an isolated owned browser profile unless existing authenticated state is essential and authorized.
- Treat remote debugging ports as sensitive; do not expose them beyond loopback.

## Validation status

Live-validated for one local form workflow in `evals/results/v2-4-browser-lanes/`. agent-browser, Playwright MCP, and cua-driver all passed 3/3; agent-browser won on agent-token footprint with near-equal speed. Stagehand primitives were blocked because no LLM credential/endpoint was available. Complex SPA/auth/iframe/download/large-DOM behavior remains unvalidated.

## Sources

- Chrome for developers: using Chrome DevTools for agents/MCP: <https://developer.chrome.com/blog/chrome-devtools-mcp>
- Chrome DevTools Protocol: <https://chromedevtools.github.io/devtools-protocol/>
- Puppeteer documentation: <https://pptr.dev/>
- ChromeDriver documentation: <https://chromedriver.chromium.org/>
- cua-driver local browser documentation: upstream `libs/cua-driver/rust/Skills/cua-driver/BROWSER.md`
