# Cua-driver MCP evaluation on Windows

## What happened

- **Paint launch and tool selection passed.** Packaged-app activation opened a fresh Paint window, and a PID and window handle from `list_windows` made the target unambiguous. The Pencil toggle reported `effect: unverifiable`, but its attached observation showed the canvas switching from Brush to Pencil and the size changing from 3 pixels to 1. A fresh window read also showed Pencil selected.
- **Painting a stroke failed in background mode.** I sent a short drag and then tried a single click inside the canvas after checking the drag's result. Both actions used a 1,500 ms pre-input readiness allowance. The driver reported the actions as posted and their effects as unverifiable. Fresh captures returned directly by the driver showed the canvas still blank. There was no pre-input refusal to trigger a readiness retry. I kept background delivery because the project instructions require explicit authorization for foreground control.
- **Notepad text entry and verification passed.** Activation returned a transient PID and an empty window list. Comparing the next `list_windows` response against the baseline revealed one new window under Notepad's existing PID. I added a fresh tab in that window and targeted its Text editor document. `type_text` confirmed the write via UIA ValuePattern. A separate screenshot-free `verify_state` exact-value predicate for `hello from the framework` returned `satisfied`, with two stable samples.
- **Owned-window cleanup passed.** Notepad's title-bar Close produced two unconfirmed PostMessage clicks and the window stayed open. File → Close tab, Don't save, and File → Close window worked through accessibility. Paint closed through File → Exit. The final window listing confirmed both test windows were gone and all 11 pre-existing Notepad handles were still present. I ended the driver session.

## Observation cost

| Paint read | Returned elements | Serialized result, UTF-8 | Driver tree token estimate |
| --- | ---: | ---: | ---: |
| Skeleton, default depth | 32 | 7,690 bytes | 684 |
| Tools drill | 6 | 1,756 bytes | 78 |

The byte figures measure the JSON-serialized tool results with screenshots disabled. They include the text and structured representations, which repeat the Markdown tree. The token estimates cover the tree as reported by the driver. Both headers showed 98 elements, while the returned counts described the actual projections. I needed the Tools group and then a single Pencil row. The drill was substantially cheaper and supplied the actionable token. I still needed canvas geometry to place a drag, so I took a separate native driver capture for that step.

## Friction and recovery

AGENTS.md explains the snapshot-token lifecycle well, but its core loop omits the skeleton-to-drill sequence and where to find the drill reference. The MCP schema lists both parameters, while the response itself did the real teaching by printing `drill=...` on each collapsed group. The generic state description also says the tool always returns a screenshot, though `include_screenshot: false` worked for both reads.

The structured next call after the Pencil toggle was useful because it discouraged repeating a stateful action. On the first follow-up, `since: latest` fell back to a full tree after the drill. Later reads with the same scope returned compact diffs. The distinction between the top-level `unverifiable` and an attached observation that already showed the intended change took interpretation. The drag message talked about confirming a drop and suggested a Move control. That advice fits dragging an item and gave me little direction for drawing on a canvas. Window identity also required care because the Notepad launch PID differed from the owning PID of the newly discovered window.

## AI-agent usability rating

**6/10.** Exact-window targeting, compact drill results, and the screenshot-free Notepad assertion made the accessible parts of the workflow dependable. I most wanted to abandon the framework after the Paint drag and click both reported delivery without a visible mark. At that point the driver could tell me to inspect again, but the inspected state gave me no workable background route for a basic drawing gesture. Cleanup added extra calls because the native Close button advertised Invoke yet went down the ineffective PostMessage route. I could finish the text check and safely close both windows through their menus, but completing this small task took substantial judgment about which reported effects to trust.
