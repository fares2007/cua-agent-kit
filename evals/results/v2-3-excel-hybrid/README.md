# V2-3 Excel hybrid proof evidence

Date: 2026-11-29
Driver: `cua-driver-0.68.0-cua-plus.exe`
Driver SHA256: `5e550e118cc4114d69ec9835f493000b2a6b485ad2b5f74cc1250720355ac2f4`
Result: **pass**

## What was proven

The proof used an agent-owned scratch `.xlsx` workbook. It refused ambiguous ownership by requiring no pre-existing Excel process, launched Excel itself, cross-verified both directions, and closed only that owned instance.

1. **COM -> CU:** COM wrote unique marker `API-TO-CU-1795981790` to `A1`; cua-driver read visible UIA `DataItem "A1"` with exactly that value.
2. **Formula/display semantics:** COM wrote `B1.Formula = "=LEN(A1)"` and `C1.Value2 = 0.125` with `C1.NumberFormat = "0.0%"`.
   - COM exposed `B1.Formula`, `B1.Value2 = 20`, `B1.Text = 20` distinctly.
   - COM exposed `C1.Value2 = 0.125` versus `C1.Text = 12.5%` distinctly.
   - UIA showed `B1 = 20` and `C1 = 12.5%`, matching formatted display text rather than raw `Value2`.
3. **CU -> COM:** cua-driver clicked `A2` and typed unique marker `CU-TO-API-1795981790` plus Enter. COM independently proved committed workbook state: `R2C1=CU-TO-API-1795981790`. Fresh UIA also displayed the value. The click/type actions honestly reported `effect:"unverifiable"`; correctness came from opposite-channel verification.
4. **`set_value` boundary:** cua-driver `set_value` on `A4` returned success, and fresh UIA showed `SET-ONLY-1795981790`, but COM's used-range scan did not contain that marker. This proves that UIA `set_value` on an Excel grid cell can create misleading uncommitted presentation state and must not be treated as a workbook write.

## Important correction

Earlier notes said the Excel grid was invisible to UIA. That was too broad. In this validated simple visible `.xlsx`, grid cells were exposed as UIA `DataItem`s when the window read used enough depth/element budget. Earlier zero-cell reads were truncation/depth artifacts. This does not prove off-screen/virtualized, hidden, merged, very large, protected, or cloud-synced sheets.

## Files

- `hybrid-excel-proof.json` — structured evidence from the passing run
- `proof-output.log` — console summary of the same run
- `com-write_a1.json`, `com-write_semantics.json`, `com-scan.json` — COM readbacks
- `hybrid-proof-scratch.xlsx` — owned scratch workbook produced by the proof
- `../../excel_hybrid_proof.py` — rerunnable proof driver
- `../../excel_hybrid_com.ps1` — PowerShell COM helper
- `../../create_excel_scratch_xlsx.ps1` — owned scratch workbook generator

Rerun only with all Excel windows closed:

```bash
python evals/excel_hybrid_proof.py --driver /path/to/cua-driver.exe
```
