# Runtime, CLI, sessions, and daemon ownership

Adapted with attribution from the MIT-licensed upstream Cua Driver skill in `trycua/cua`.

## CLI and MCP

Health and introspection:

```bash
cua-driver --version
cua-driver doctor
cua-driver list-tools
cua-driver describe get_window_state
cua-driver list-apps
cua-driver list-windows
```

One-shot CLI execution:

```bash
cua-driver call get_window_state '{"pid":1234,"window_id":5678}'
```

On Windows PowerShell 5.1, positional JSON arguments have inner double quotes stripped before reaching the native executable. Pipe JSON via stdin instead (or use PowerShell 7+ `pwsh`):

```powershell
'{"pid":1234,"window_id":5678}' | cua-driver call get_window_state
```

One-shot CLI calls use the shared daemon. If the daemon reports a contract mismatch, do not stop or restart it while it may own browser/app lifecycles for someone else. A persistent `cua-driver mcp` stdio connection can own a private runtime on Windows/Linux and is the safer isolated path for eval harnesses.

For MCP client configuration use the absolute executable path and `args:["mcp"]`.

## Sessions and cleanup

Use one short descriptive session label for a task and repeat it across calls. The same label preserves snapshot continuity, lifecycle ownership, incremental reads, and browser bindings. End it with `end_session`:

```json
{"session":"my-task-label"}
```

This is essential for driver-owned isolated browsers. Never stop the shared daemon merely to clean up your task; it may own other sessions.
