# Agent rules for Cua computer use

- Prefer APIs, CLIs, and files over GUI control. Use cua-driver only when the result genuinely lives in a graphical application.
- Always target an exact `(pid, window_id)`. Never use desktop-scope input as a shortcut.
- Keep input in the default background mode. Do not request foreground delivery on a machine someone is using unless the user explicitly authorizes visible control.
- Read `get_window_state` before acting; use current `element_token` values; verify postconditions independently. `sent`, `effect:"unverifiable"`, and verify-state `unknown` are not success.
- Never type into, close, resize, or otherwise mutate a pre-existing user window. On Windows, be especially careful with single-instance/restoring apps such as Notepad and Explorer.
- Prefer driver-owned isolated browser profiles unless the user explicitly asks to use their signed-in browser. Run `end_session` for every browser session you create.
- Do not overwrite a non-empty clipboard or read clipboard text unless the task requires it and the user authorized it.
- Confirm before irreversible or outward-facing actions: send, delete, purchase, publish, or credential entry.
