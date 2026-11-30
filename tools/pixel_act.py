"""pixel_act — the invocable pixel-lane cascade tool (V3-O5).

One command: screenshot a window, ground a natural-language target with a local
VLM sidekick, act at the grounded coordinates, verify. No accessibility refs,
no DOM — the lane of last resort for canvas/visual/foreign surfaces, with the
same escalation contract as cascade_form: ambiguous or unverified outcomes come
back as structured JSON, never silent guesses.

Requires: llama-server (llama.cpp) + a GGUF VLM. Measured sidekicks:
UI-TARS-1.5-7B Q4_K_M (default; center-accurate) or Holo1.5-3B (lighter, needs
center-prompting). Server lifecycle: connects to a running server or starts
one; --keep-warm leaves it up for subsequent calls (VRAM cost documented).

Example:
  python tools/pixel_act.py --pid 1234 --window-id 5678 --target "the Submit button" --action click
  python tools/pixel_act.py --pid 1234 --window-id 5678 --target "the Name field" --action click-type --text "Ada"
"""
import argparse, base64, json, re, statistics, subprocess, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "evals"))
from cua_mcp import McpClient

DRIVER = r"C:\Users\Work\Documents\antigravity\cua-work\dist\cua-driver-0.68.0-cua-plus.exe"
LLAMA = r"D:\tools\llama-prism\win-cuda13\llama-server.exe"
MODELS = {
    "ui-tars": (r"D:\cua-s1-models\UI-TARS-1.5-7B-GGUF\UI-TARS-1.5-7B.Q4_K_M.gguf",
                r"D:\cua-s1-models\UI-TARS-1.5-7B-GGUF\UI-TARS-1.5-7B.mmproj-Q8_0.gguf"),
    "holo": (r"D:\cua-s1-models\Holo1.5-3B-GGUF\Holo1.5-3B.Q4_K_M.gguf",
             r"D:\cua-s1-models\Holo1.5-3B-GGUF\Holo1.5-3B.mmproj-Q8_0.gguf"),
}

def server_up(port):
    try:
        return json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).read()).get("status") == "ok"
    except Exception:
        return False

def ensure_server(model_key, port, keep_warm):
    if server_up(port):
        return None, True
    model, mmproj = MODELS[model_key]
    log = open(Path.home() / "pixel_act_llama.log", "w")
    proc = subprocess.Popen([LLAMA, "-m", model, "--mmproj", mmproj, "-ngl", "99", "-c", "8192",
                             "--port", str(port), "--host", "127.0.0.1"], stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + 120
    while time.time() < deadline:
        if server_up(port):
            return proc, False
        time.sleep(1)
    proc.terminate()
    raise RuntimeError("llama-server did not become healthy within 120s")

def ground(port, png_bytes, target, w, h):
    b64 = base64.b64encode(png_bytes).decode()
    prompt = f"Locate the center of the {target}. Respond with only the coordinates (x, y)."
    body = json.dumps({"messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
        {"type": "text", "text": prompt}]}], "max_tokens": 96, "temperature": 0, "cache_prompt": False}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        resp = json.loads(r.read())
    ms = (time.perf_counter() - t) * 1000
    text = resp["choices"][0]["message"]["content"]
    m = re.search(r"\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", text)
    if not m:
        return None, ms, text
    x, y = float(m.group(1)), float(m.group(2))
    if x > w or y > h:  # normalized 0-1000 rescale
        x, y = x * w / 1000.0, y * h / 1000.0
    return (round(x), round(y)), ms, text

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--window-id", type=int, required=True)
    ap.add_argument("--target", required=True, help="natural-language description of the element")
    ap.add_argument("--action", choices=["click", "click-type"], default="click")
    ap.add_argument("--text", default="")
    ap.add_argument("--model", choices=list(MODELS), default="ui-tars")
    ap.add_argument("--port", type=int, default=8301)
    ap.add_argument("--keep-warm", action="store_true", help="leave the GPU server running for subsequent calls")
    ap.add_argument("--out", help="write structured result JSON here")
    args = ap.parse_args()

    result = {"target": args.target, "action": args.action, "phases": {}}
    proc = None
    try:
        proc, reused = ensure_server(args.model, args.port, args.keep_warm)
        result["phases"]["server"] = {"reused": reused}
        with McpClient(DRIVER) as c:
            t = time.perf_counter()
            shot = c.call("get_window_state", {"pid": args.pid, "window_id": args.window_id,
                                               "include_accessibility_tree": False})
            result["phases"]["screenshot"] = {"ms": round((time.perf_counter() - t) * 1000)}
            # extract png bytes: MCP image content block
            png = None
            for block in shot.get("content", []):
                if block.get("type") == "image":
                    png = base64.b64decode(block["data"])
                    break
            if png is None:
                # fallback: driver screenshot tool if state has no image
                result["status"] = "escalate"
                result["escalation"] = {"reason": "no image block in get_window_state response; use the driver screenshot tool wiring of your harness"}
                print(json.dumps(result, indent=1))
                return
            import struct
            w, h = struct.unpack(">II", png[16:24])
            xy, gms, raw = ground(args.port, png, args.target, w, h)
            result["phases"]["ground"] = {"ms": round(gms, 1), "xy": xy, "raw": raw[:120]}
            if xy is None:
                result["status"] = "escalate"
                result["escalation"] = {"reason": f"VLM output unparseable: {raw[:120]}", "suggested": "rephrase target or escalate to frontier vision"}
                print(json.dumps(result, indent=1))
                return
            # convert window-relative to screen coords? driver mouse tools take window-relative per cua-plus contract
            t = time.perf_counter()
            click_res = c.call("click", {"pid": args.pid, "window_id": args.window_id, "x": xy[0], "y": xy[1]})
            result["phases"]["click_result"] = {"isError": bool(click_res.get("isError")),
                                                "tail": click_res["content"][0]["text"][-140:] if click_res.get("content") else ""}
            if args.action == "click-type" and args.text:
                type_res = c.call("type_text", {"pid": args.pid, "window_id": args.window_id,
                                                "x": xy[0], "y": xy[1], "text": args.text})
                result["phases"]["type_result"] = {"isError": bool(type_res.get("isError")),
                                                   "tail": type_res["content"][0]["text"][-140:] if type_res.get("content") else ""}
            result["phases"]["act"] = {"ms": round((time.perf_counter() - t) * 1000)}
            result["status"] = "acted-unverified"
            result["note"] = "verify the outcome through an independent channel appropriate to the surface; pixel lane cannot self-verify without another grounding pass"
    finally:
        if proc is not None and not args.keep_warm:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            result["phases"]["server_shutdown"] = "terminated (GPU released)"
        elif proc is not None:
            result["phases"]["server_shutdown"] = "kept warm per --keep-warm"
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))

if __name__ == "__main__":
    main()
