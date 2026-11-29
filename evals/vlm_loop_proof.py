"""V2-5 L2 loop closure proof: pixel-only form completion through a local VLM.

No accessibility refs, no DOM selectors: screenshot -> Holo1.5-3B grounds the
target -> agent-browser mouse clicks the predicted coordinates -> real keystrokes
type into whatever received focus -> exact result verified in a fresh snapshot.
This closes the VLM-coordinate->click->verify loop that vlm_sidekick_probe.py
only measured as grounding accuracy.
"""
import argparse, base64, functools, http.server, json, re, socketserver, subprocess, threading, time, urllib.request
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def serve():
    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(EVAL_DIR / "fixtures")))
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    return srv, th, f"http://127.0.0.1:{srv.server_address[1]}/form.html"

def ab(node_root, args, session):
    cli = Path(node_root) / "node_modules/agent-browser/bin/agent-browser.js"
    cp = subprocess.run(["node", str(cli)] + args + ["--session", session], capture_output=True, text=True, timeout=30)
    if cp.returncode:
        raise RuntimeError((cp.stderr + cp.stdout).strip()[:400])
    return cp.stdout

def ground(port, img_b64, prompt):
    body = json.dumps({"messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img_b64}},
        {"type": "text", "text": prompt}]}], "max_tokens": 96, "temperature": 0}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read())
    dt = (time.perf_counter() - t) * 1000
    m = re.search(r"\((\d+),\s*(\d+)\)", resp["choices"][0]["message"]["content"])
    if not m:
        raise RuntimeError("no coordinates in VLM response: " + resp["choices"][0]["message"]["content"][:120])
    return int(m.group(1)), int(m.group(2)), round(dt, 1)

def click_xy(node_root, session, x, y):
    ab(node_root, ["mouse", "move", str(x), str(y)], session)
    ab(node_root, ["mouse", "down"], session)
    ab(node_root, ["mouse", "up"], session)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--node-root", required=True)
    ap.add_argument("--llama-server", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--mmproj", required=True)
    ap.add_argument("--port", type=int, default=8302)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    log = open(str(out / "llama-server.log"), "w")
    proc = subprocess.Popen([args.llama_server, "-m", args.model, "--mmproj", args.mmproj,
                             "-ngl", "99", "-c", "8192", "--port", str(args.port), "--host", "127.0.0.1"],
                            stdout=log, stderr=subprocess.STDOUT)
    steps = []
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            try:
                if json.loads(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/health", timeout=2).read()).get("status") == "ok":
                    break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError("llama-server not healthy")
        srv, th, url = serve()
        session = f"v25loop{int(time.time())%100000}"
        started = time.monotonic()
        try:
            ab(args.node_root, ["open", url], session)
            shot = str(out / "loop-screenshot.png")
            ab(args.node_root, ["screenshot", shot], session)
            img_b64 = base64.b64encode(Path(shot).read_bytes()).decode()
            plan = [("Name text input field", "type", "Ada"), ("Message text area", "type", "cua-browser-check"), ("Submit eval form button", "click", None)]
            for label, kind, text in plan:
                x, y, ms = ground(args.port, img_b64, f"Locate the center of the {label}. Respond with only the coordinates (x, y).")
                click_xy(args.node_root, session, x, y)
                if kind == "type":
                    ab(args.node_root, ["keyboard", "type", text], session)
                steps.append({"target": label, "xy": [x, y], "grounding_ms": ms})
            final = ab(args.node_root, ["snapshot"], session)
            ok = "submitted name=Ada; message=cua-browser-check" in final
            result = {"proof": "V2-5 L2 pixel-only loop closure", "status": "pass" if ok else "fail",
                      "steps": steps, "total_s": round(time.monotonic() - started, 2),
                      "note": "no accessibility refs or DOM selectors used for any action; verification via fresh snapshot",
                      "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            if not ok:
                result["final_excerpt"] = final[:300]
        finally:
            try: ab(args.node_root, ["close"], session)
            except Exception: pass
            srv.shutdown(); srv.server_close(); th.join(timeout=2)
        (out / "vlm-loop-proof.json").write_text(json.dumps(result, indent=1))
        print(json.dumps(result, indent=1))
    finally:
        proc.terminate()
        try: proc.wait(timeout=10)
        except subprocess.TimeoutExpired: proc.kill()
        log.close()

if __name__ == "__main__":
    main()
