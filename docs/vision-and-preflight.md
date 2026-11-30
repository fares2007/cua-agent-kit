# Vision grounding & hybrid preflight tools

Two dependency-free Python stdlib helpers shipped under `tools/` make `cua-driver` substantially easier to operate on custom-painted desktop apps (Qt/CAD toolbars, canvases, Electron) and heterogeneous workstations.

## 1. `tools/cua_vision.py` — zero-guesswork coordinate grid & visual diff

When a window exposes custom-painted toolbars (e.g. Autodesk Fusion's `QATToolBar-0` / `QTABTabBar-0`) or `tree_format:"elements"` is hidden by a `content[]`-only MCP host, guessing pixel coordinates wastes turns.

```bash
# Full-window coordinate overlay in screenshot space
python tools/cua_vision.py grid shot.png grid.png --step 100

# Zoomed 2x toolbar crop labeled in ORIGINAL screenshot coordinates
python tools/cua_vision.py grid shot.png toolbar.png --crop 450,0,1250,90 --scale 2 --step 50 --mark 592,47:File

# Independent visual verification + bounding box of what changed
python tools/cua_vision.py diff before.png after.png --out diff.png
```

`grid` preserves original window screenshot coordinates on every label even when cropped and upscaled, so the `(x, y)` you read off the zoomed image goes straight into `click({pid, window_id, x, y})`. `diff` proves whether an action visibly changed the window and returns `changed_bbox` showing where a popup, stroke, or scroll landed.

## 2. `tools/cua_preflight.py` — read-only hybrid channel discovery

Implements the non-launching detection principles from [`docs/hybrid/pairing-with-cua-plus.md`](hybrid/pairing-with-cua-plus.md):

```bash
python tools/cua_preflight.py
python tools/cua_preflight.py --json
```

Reports `cua-driver` version + flavor (`official` vs `cua-plus`), `agent-browser` status, `git`/`gh` availability (including GitHub Desktop bundled `git.exe`), and per-app hybrid channel readiness (`native-ready`, `native-needs-setup`, `cu-only`, `not-detected`) for Fusion 360, Excel, SolidWorks, Blender, KiCad, and Chromium without launching any application or modifying any config.
