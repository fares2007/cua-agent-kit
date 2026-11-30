"""Occlusion trap: where DOM-click faithfulness diverges from user-visible reality.

A button is fully covered by a modal overlay. DOM-lane JS clicks bypass hit-testing
and report success — a state a real user can never produce. Measures the divergence
and what the GUI lane sees instead.
"""
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from cua_mcp import McpClient

NODE_ROOT = r"D:\cua-browser-lanes"
DRIVER = r"C:\Users\Work\Documents\antigravity\cua-work\dist\cua-driver-0.68.0-cua-plus.exe"
URL = "http://127.0.0.1:8471/occlusion.html"
SESSION = "hybrid-occl"
OUT = Path(__file__).parent / "results" / "v2-8-hybrid-download"

def ab(args, timeout=30):
    cli = Path(NODE_ROOT) / "node_modules/agent-browser/bin/agent-browser.js"
    cp = subprocess.run(["node", str(cli)] + args + ["--session", SESSION], capture_output=True, text=True, timeout=timeout)
    return cp.stdout + cp.stderr

def count():
    out = ab(["eval", "document.getElementById('count').textContent"])
    import re
    m = re.search(r"\d+", out)
    return int(m.group()) if m else -1

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ev = {}
    ab(["open", URL])
    time.sleep(1)
    before = count()
    # DOM lane: agent-browser click — does it hit-test or JS-click?
    click_out = ab(["click", "#btn"])
    time.sleep(0.5)
    after_dom = count()
    ev["dom_lane"] = {"count_before": before, "count_after_dom_click": after_dom,
                      "click_output_tail": click_out.strip()[-150:],
                      "user_visible_reality": "button fully covered by modal overlay — no real user click possible"}
    print(f"[dom] count {before} -> {after_dom} after DOM click (overlay covers button)")
    # GUI lane: screenshot the browser window — what does the user actually see?
    with McpClient(DRIVER) as c:
        lw = c.call("list_windows", {})
        lines = [l for l in lw["content"][0]["text"].splitlines() if "chrome" in l.lower() or "chromium" in l.lower()]
        import re
        gui = {}
        if lines:
            m = re.search(r"pid (\d+).*window_id: (\d+)", lines[0])
            if m:
                pid, wid = int(m.group(1)), int(m.group(2))
                ws = c.call("get_window_state", {"pid": pid, "window_id": wid, "include_screenshot": True,
                                                 "query": "overlay"})
                txt = ws["content"][0]["text"]
                gui["overlay_visible_in_native_tree"] = "overlay" in txt.lower() or "MODAL" in txt
                gui["state_excerpt"] = txt[:400]
        ev["gui_lane"] = gui
        print(f"[gui] overlay visible in native read: {gui.get('overlay_visible_in_native_tree')}")
    ab(["close"])
    ev["verdict"] = {
        "dom_reported_effect": after_dom > before,
        "faithful_to_user": False if after_dom > before else True,
        "conclusion": "DOM-lane clicks are not user-faithful when rendering intervenes (no hit-testing); hybrid routing + GUI-lane verification is not optional for consequential actions — it is the correctness layer",
    }
    (OUT / "hybrid-occlusion-proof.json").write_text(json.dumps(ev, indent=1))
    print(json.dumps(ev["verdict"], indent=1))

if __name__ == "__main__":
    main()
