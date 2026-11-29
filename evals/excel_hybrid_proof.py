import argparse, hashlib, json, subprocess, sys, tempfile, time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR))
from cua_mcp import McpClient, structured, tool_ok, tool_error_text, content_text
from run import EvalContext, list_app_windows

parser = argparse.ArgumentParser(description="Owned-scratch Excel COM+CUA bidirectional proof. Refuses to run if Excel is already open.")
parser.add_argument("--driver", required=True, help="Path to cua-driver executable")
parser.add_argument("--out", default=str(EVAL_DIR / "results" / "v2-3-excel-hybrid"), help="Evidence/output directory")
args = parser.parse_args()

ROOT = Path(args.out).resolve()
ROOT.mkdir(parents=True, exist_ok=True)
DRIVER = args.driver
COM_PS1 = EVAL_DIR / "excel_hybrid_com.ps1"
CREATE_PS1 = EVAL_DIR / "create_excel_scratch_xlsx.ps1"
OUT = ROOT / "hybrid-excel-proof.json"
SESSION = "v23-excel-proof"
STAMP = str(int(time.time()))
API_MARKER = "API-TO-CU-" + STAMP
CU_MARKER = "CU-TO-API-" + STAMP
SET_MARKER = "SET-ONLY-" + STAMP

def com(action, value="", timeout=30):
    out = ROOT / f"com-{action}.json"
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(COM_PS1), "-Action", action, "-OutFile", str(out)]
    if value:
        cmd += ["-Value", value]
    last = None
    for _ in range(12):
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if cp.returncode == 0 and out.exists():
            return json.loads(out.read_text())
        last = (cp.stderr or cp.stdout).strip()
        time.sleep(0.8)
    raise AssertionError(f"COM {action} failed: {last}")

def close_excel():
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(COM_PS1), "-Action", "close"], capture_output=True, timeout=20)

def excel_running():
    cp = subprocess.run(["tasklist", "/FI", "IMAGENAME eq EXCEL.EXE", "/NH"], capture_output=True, text=True, timeout=10)
    return "EXCEL.EXE" in cp.stdout.upper()

if excel_running():
    raise SystemExit("refusing Excel hybrid proof: an Excel process already exists; close all Excel windows so the proof owns the instance")

scratch = ROOT / "hybrid-proof-scratch.xlsx"
scratch.unlink(missing_ok=True)
create = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(CREATE_PS1), "-Path", str(scratch)], capture_output=True, text=True, timeout=45)
if create.returncode != 0 or not scratch.exists():
    raise AssertionError("could not create scratch xlsx: " + (create.stderr or create.stdout))
subprocess.Popen(["cmd", "/c", "start", "", "excel.exe", str(scratch)], shell=False)
client = McpClient(DRIVER); client.start()
evidence = {
    "markers": {"api": API_MARKER, "cu": CU_MARKER, "set_only": SET_MARKER},
    "driver": DRIVER,
    "driver_sha256": hashlib.sha256(Path(DRIVER).read_bytes()).hexdigest(),
    "ownership": {
        "preflight_no_excel_process": True,
        "agent_created_scratch_workbook": str(scratch),
        "proof_closes_only_owned_instance": True,
    },
}
try:
    with tempfile.TemporaryDirectory() as td:
        ctx = EvalContext(client, SESSION, Path(td))
        wins = []
        deadline = time.time() + 25
        last_id = None
        stable_reads = 0
        while time.time() < deadline:
            wins = list_app_windows(ctx, "Excel")
            if wins:
                current_id = int(wins[0]["window_id"])
                stable_reads = stable_reads + 1 if current_id == last_id else 0
                last_id = current_id
                if stable_reads >= 2:
                    break
            time.sleep(0.8)
        if not wins: raise AssertionError("Excel window did not appear")
        w = wins[0]
        base = {"pid": int(w["pid"]), "window_id": int(w["window_id"]), "session": SESSION}
        evidence["window"] = {"pid": base["pid"], "window_id": base["window_id"], "title": w.get("title")}

        def read_elements():
            r = ctx.call("get_window_state", {**base, "include_screenshot": False, "full_output": True, "max_elements": 1200, "timeout_ms": 10000}, timeout=35)
            if not tool_ok(r):
                detail = (content_text(r) or tool_error_text(r) or json.dumps(r))[:500]
                raise AssertionError("Excel read failed: " + detail)
            return structured(r).get("elements") or []

        def cell(label):
            return next((e for e in read_elements() if e.get("label") == label and e.get("role") == "DataItem"), None)

        # Direction 1: native COM mutates the workbook; CU verifies exact visible UIA state.
        evidence["com_write"] = com("write_a1", API_MARKER)
        time.sleep(0.7)
        a1 = cell("A1")
        evidence["direction1"] = {"cell": a1, "pass": bool(a1 and a1.get("value") == API_MARKER and a1.get("selected") is True)}

        # Formula/formatting semantics: COM exposes Formula/Value2/Text distinctly; UIA exposes presentation.
        sem = com("write_semantics")
        time.sleep(0.7)
        b1 = cell("B1")
        c1 = cell("C1")
        evidence["formula_format_semantics"] = {
            "com": sem, "uia_b1": b1, "uia_c1": c1,
            "b1_uia_matches_text": bool(b1 and b1.get("value") == sem.get("b1Text")),
            "c1_uia_matches_text": bool(c1 and c1.get("value") == sem.get("c1Text")),
        }
        evidence["formula_format_semantics"]["pass"] = (
            evidence["formula_format_semantics"]["b1_uia_matches_text"]
            and evidence["formula_format_semantics"]["c1_uia_matches_text"]
        )

        # Direction 2: CU clicks the cell and types into Excel; COM independently verifies committed workbook state.
        a2 = cell("A2")
        if not a2 or not a2.get("element_token"): raise AssertionError("A2 cell token missing")
        click = ctx.call("click", {**base, "element_token": a2["element_token"]}, timeout=20)
        time.sleep(0.4)
        typed = ctx.call("type_text", {**base, "text": CU_MARKER + "\r"}, timeout=20)
        time.sleep(1.0)
        scan_after_type = com("scan")
        uia_a2 = cell("A2")
        evidence["direction2"] = {
            "click_ok": tool_ok(click), "type_ok": tool_ok(typed),
            "click_effect": (structured(click) or {}).get("effect"), "type_effect": (structured(typed) or {}).get("effect"),
            "com_scan": scan_after_type, "uia_a2": uia_a2,
            "pass": f"R2C1={CU_MARKER}" in scan_after_type.get("cells", "") and bool(uia_a2 and uia_a2.get("value") == CU_MARKER),
        }

        # Negative/validation boundary: UIA ValuePattern on a grid DataItem can produce a convincing
        # same-channel readback without committing workbook state. This must stay documented.
        a4 = cell("A4")
        if not a4 or not a4.get("element_token"): raise AssertionError("A4 cell token missing")
        set_result = ctx.call("set_value", {**base, "element_token": a4["element_token"], "value": SET_MARKER}, timeout=20)
        time.sleep(0.6)
        uia_a4 = cell("A4")
        scan_after_set = com("scan")
        evidence["set_value_boundary"] = {
            "tool_ok": tool_ok(set_result), "effect": (structured(set_result) or {}).get("effect"),
            "uia_value": uia_a4.get("value") if uia_a4 else None,
            "com_cells": scan_after_set.get("cells", ""),
            "uia_shows_uncommitted_value": bool(uia_a4 and uia_a4.get("value") == SET_MARKER and SET_MARKER not in scan_after_set.get("cells", "")),
        }
        evidence["pass"] = evidence["direction1"]["pass"] and evidence["formula_format_semantics"]["pass"] and evidence["direction2"]["pass"] and evidence["set_value_boundary"]["uia_shows_uncommitted_value"]
        OUT.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(json.dumps({k: evidence[k] for k in ["pass", "direction1", "formula_format_semantics", "direction2", "set_value_boundary"]}, indent=2)[:5000])
        if not evidence["pass"]: raise SystemExit(1)
finally:
    try: close_excel()
    finally: client.close()
