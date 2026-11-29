# Browser automation with Cua Driver

Adapted with attribution from the MIT-licensed upstream Cua Driver skill in `trycua/cua`.

Use the typed browser tool family for page content. Do not drive browser pages through desktop coordinates unless the browser surface itself is the subject.

## Safe profile choice

If the task does not need the user's login state, use a driver-owned isolated profile:

```json
{"allow_launch":true,"profile":{"mode":"isolated_new"},"session":"my-browser-task"}
```

`browser_prepare` returns `prepared_pid`. List windows for that pid, choose the browser window, and bind it:

```json
{"pid":1234,"window_id":5678,"session":"my-browser-task"}
```

For exact mutation you want `binding_quality:"exact"` and `mutation_allowed:true`. If Chromium orientation finds multiple candidate targets, passing the exact native window resolves the right one. Do not bind or mutate the user's normal browser profile unless the user explicitly asked.

`browser_navigate` accepts `http:`, `https:`, and `about:` URLs. Serve local HTML through a local HTTP server rather than relying on `file://`.

## Snapshot and refs

Use `get_browser_state` with `snapshot_format:"semantic_v2"`. A ref such as `p1:2` belongs to that session/document/snapshot. Interact with typed actions:

- `browser_type` for text inputs/textareas;
- `browser_click` for buttons/links and trusted clicks;
- `browser_pointer` when mouse semantics are required;
- `browser_select`, `browser_scroll`, `browser_wait_for`, and `browser_download` where applicable.

Navigation and newer snapshots invalidate refs. Re-snapshot after navigation or mutation and verify a postcondition from fresh state.

`end_session` is the correct cleanup for a driver-owned isolated browser. It closes the profile/browser owned by that session without touching the user's normal browser.
