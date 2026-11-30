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

from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any


def _load_resolvers() -> tuple[Any, Any, Any]:
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from resolve import resolve_driver, resolve_llama_server, resolve_vlm_files

    return resolve_driver, resolve_llama_server, resolve_vlm_files


def _load_cua_mcp() -> tuple[Any, Any, Any, Any]:
    evals_dir = str(Path(__file__).resolve().parent.parent / "evals")
    if evals_dir not in sys.path:
        sys.path.insert(0, evals_dir)
    from cua_mcp import McpClient, structured, tool_error_text, tool_ok

    return McpClient, structured, tool_error_text, tool_ok


def is_background_unavailable(result: dict[str, Any]) -> bool:
    """Return True when a cua-driver result refused background delivery."""
    sc = result.get("structuredContent")
    if isinstance(sc, dict):
        refusal = sc.get("refusal")
        if isinstance(refusal, dict) and refusal.get("code") == "background_unavailable":
            return True
        if sc.get("code") == "background_unavailable":
            return True
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            if "background_unavailable" in str(item.get("text") or ""):
                return True
    return False


def server_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as resp:
            return json.loads(resp.read()).get("status") == "ok"
    except Exception:
        return False


def ensure_server(
    llama_server: str,
    model: str,
    mmproj: str,
    port: int,
) -> tuple[subprocess.Popen[bytes] | None, bool]:
    if server_up(port):
        return None, True
    log_path = Path.home() / "pixel_act_llama.log"
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [
                llama_server,
                "-m",
                model,
                "--mmproj",
                mmproj,
                "-ngl",
                "99",
                "-c",
                "8192",
                "--port",
                str(port),
                "--host",
                "127.0.0.1",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    deadline = time.time() + 120
    while time.time() < deadline:
        if server_up(port):
            return proc, False
        time.sleep(1)
    proc.terminate()
    raise RuntimeError("llama-server did not become healthy within 120s")


def ground(port: int, png_bytes: bytes, target: str, w: int, h: int) -> tuple[tuple[int, int] | None, float, str]:
    b64 = base64.b64encode(png_bytes).decode()
    prompt = f"Locate the center of the {target}. Respond with only the coordinates (x, y)."
    body = json.dumps(
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            "max_tokens": 96,
            "temperature": 0,
            "cache_prompt": False,
        }
    ).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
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


def _call_with_optional_foreground(
    client: Any,
    tool: str,
    args: dict[str, Any],
    delivery_mode: str,
    allow_foreground: bool,
    tool_ok: Any,
) -> tuple[dict[str, Any], str | None]:
    call_args = dict(args)
    call_args["delivery_mode"] = delivery_mode
    res = client.call(tool, call_args)
    if not tool_ok(res) and is_background_unavailable(res) and allow_foreground and delivery_mode == "background":
        fg_args = dict(args)
        fg_args["delivery_mode"] = "foreground"
        res = client.call(tool, fg_args)
        return res, "foreground"
    return res, None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--window-id", type=int, required=True)
    ap.add_argument("--target", required=True, help="natural-language description of the element")
    ap.add_argument("--action", choices=["click", "click-type"], default="click")
    ap.add_argument("--text", default="")
    ap.add_argument("--model", choices=["ui-tars", "holo"], default="ui-tars")
    ap.add_argument("--driver", help="path to cua-driver executable (or set CUA_DRIVER)")
    ap.add_argument("--llama-server", help="path to llama-server executable (or set LLAMA_SERVER)")
    ap.add_argument("--models-dir", help="directory containing VLM GGUF folders (or set CUA_MODELS_DIR)")
    ap.add_argument("--model-path", help="explicit GGUF model file path (requires --mmproj-path)")
    ap.add_argument("--mmproj-path", help="explicit GGUF mmproj file path (requires --model-path)")
    ap.add_argument("--delivery-mode", choices=["background", "foreground"], default="background")
    ap.add_argument(
        "--allow-foreground",
        action="store_true",
        help="retry once with delivery_mode='foreground' when cua-driver refuses background input",
    )
    ap.add_argument("--session", default="pixel-act")
    ap.add_argument("--port", type=int, default=8301)
    ap.add_argument("--keep-warm", action="store_true", help="leave the GPU server running for subsequent calls")
    ap.add_argument("--out", help="write structured result JSON here")
    args = ap.parse_args()

    resolve_driver, resolve_llama_server, resolve_vlm_files = _load_resolvers()
    mcp_client_cls, _structured, tool_error_text, tool_ok = _load_cua_mcp()

    driver_path = resolve_driver(args.driver)
    llama_path = resolve_llama_server(args.llama_server)
    model_path, mmproj_path = resolve_vlm_files(
        args.model,
        model_path=args.model_path,
        mmproj_path=args.mmproj_path,
        models_dir=args.models_dir,
    )

    result: dict[str, Any] = {"target": args.target, "action": args.action, "phases": {}}
    proc: subprocess.Popen[bytes] | None = None
    try:
        proc, reused = ensure_server(llama_path, model_path, mmproj_path, args.port)
        result["phases"]["server"] = {"reused": reused}
        with mcp_client_cls(driver_path) as c:
            t = time.perf_counter()
            shot = c.call(
                "get_window_state",
                {
                    "pid": args.pid,
                    "window_id": args.window_id,
                    "include_accessibility_tree": False,
                    "session": args.session,
                },
            )
            result["phases"]["screenshot"] = {"ms": round((time.perf_counter() - t) * 1000)}
            png = None
            for block in shot.get("content", []):
                if block.get("type") == "image":
                    png = base64.b64decode(block["data"])
                    break
            if png is None:
                result["status"] = "escalate"
                result["escalation"] = {
                    "reason": "no image block in get_window_state response; use the driver screenshot tool wiring of your harness"
                }
                print(json.dumps(result, indent=1))
                return
            w, h = struct.unpack(">II", png[16:24])
            xy, gms, raw = ground(args.port, png, args.target, w, h)
            result["phases"]["ground"] = {"ms": round(gms, 1), "xy": xy, "raw": raw[:120]}
            if xy is None:
                result["status"] = "escalate"
                result["escalation"] = {
                    "reason": f"VLM output unparseable: {raw[:120]}",
                    "suggested": "rephrase target or escalate to frontier vision",
                }
                print(json.dumps(result, indent=1))
                return
            t = time.perf_counter()
            click_res, escalated_click = _call_with_optional_foreground(
                c,
                "click",
                {"pid": args.pid, "window_id": args.window_id, "x": xy[0], "y": xy[1], "session": args.session},
                args.delivery_mode,
                args.allow_foreground,
                tool_ok,
            )
            click_info: dict[str, Any] = {
                "isError": not tool_ok(click_res),
                "tail": click_res["content"][0]["text"][-140:] if click_res.get("content") else "",
            }
            if escalated_click:
                click_info["escalated_delivery"] = escalated_click
            result["phases"]["click_result"] = click_info
            if not tool_ok(click_res):
                result["phases"]["act"] = {"ms": round((time.perf_counter() - t) * 1000)}
                result["status"] = "escalate"
                result["escalation"] = {
                    "reason": f"click failed: {tool_error_text(click_res)}",
                    "suggested": (
                        "re-run with --allow-foreground if visible control is authorized"
                        if is_background_unavailable(click_res)
                        else "inspect window state and retry"
                    ),
                    "error": tool_error_text(click_res),
                }
                print(json.dumps(result, indent=1))
                return

            if args.action == "click-type" and args.text:
                type_res, escalated_type = _call_with_optional_foreground(
                    c,
                    "type_text",
                    {
                        "pid": args.pid,
                        "window_id": args.window_id,
                        "x": xy[0],
                        "y": xy[1],
                        "text": args.text,
                        "session": args.session,
                    },
                    args.delivery_mode,
                    args.allow_foreground,
                    tool_ok,
                )
                type_info: dict[str, Any] = {
                    "isError": not tool_ok(type_res),
                    "tail": type_res["content"][0]["text"][-140:] if type_res.get("content") else "",
                }
                if escalated_type:
                    type_info["escalated_delivery"] = escalated_type
                result["phases"]["type_result"] = type_info
                if not tool_ok(type_res):
                    result["phases"]["act"] = {"ms": round((time.perf_counter() - t) * 1000)}
                    result["status"] = "escalate"
                    result["escalation"] = {
                        "reason": f"type_text failed: {tool_error_text(type_res)}",
                        "suggested": (
                            "re-run with --allow-foreground if visible control is authorized"
                            if is_background_unavailable(type_res)
                            else "inspect window state and retry"
                        ),
                        "error": tool_error_text(type_res),
                    }
                    print(json.dumps(result, indent=1))
                    return

            result["phases"]["act"] = {"ms": round((time.perf_counter() - t) * 1000)}
            result["status"] = "acted-unverified"
            result["note"] = (
                "verify the outcome through an independent channel appropriate to the surface; "
                "pixel lane cannot self-verify without another grounding pass"
            )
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
        Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
