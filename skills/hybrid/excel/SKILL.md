---
name: hybrid-excel
description: Use when operating Microsoft Excel through both cua-driver computer use and the native Excel COM object model. Covers attach-first workbook automation, formula/value verification, visible-sheet cross-checks, dialogs, and safe save/export behavior.
metadata:
  app_id: excel
  native_channel_type: com-api
  validation: docs-only
  platforms: windows-macos-partial
---

# Hybrid Excel

Excel is the low-risk validation example for COM-based hybrid automation: the object model is mature, easy to inspect, and independent of CAD licensing complexity, while the visible grid still requires CU because formatting, hidden rows, calculation state, dialogs, and active workbook identity can make semantics and presentation differ.

## Scope and ownership

Classify workbooks as agent-owned scratch, user-open attached, or unknown. Never save over, close, delete, overwrite exports, change external links/connections, or interact with macros/add-ins without explicit confirmation.

## Channels

### CU channel: cua-driver

- Bind exact `EXCEL.EXE` window `(pid, window_id)`.
- UIA often exposes ribbon/dialog/cell-grid metadata better than a custom CAD viewport, but visible values are still presentation evidence, not semantic proof.
- Expect protected-view banners, calculation/update links prompts, password/macro warnings, save-as dialogs, coauthoring/sync state, and recovery panes.

### Native channel: Excel COM object model

Attach-first PowerShell shape:

```powershell
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$wb = $excel.ActiveWorkbook
$ws = $wb.ActiveSheet
```

Attach/create Python shape (`pywin32` required):

```python
import win32com.client
excel = win32com.client.GetActiveObject("Excel.Application")  # attach if running
# Dispatch("Excel.Application") can create/start an instance; use only for owned scratch work.
wb = excel.ActiveWorkbook
ws = wb.ActiveSheet
```

Key object concepts:

- `Application`: workbooks, windows, calculation mode/state, visible state.
- `Workbook`: sheets, names, path, saved/dirty state, external links/connections.
- `Worksheet`: cells, used range, visibility, protection.
- `Range`: `Value2`, `Formula`, `Text`, number format, row/column metadata.
- `PivotTable`, charts, tables/ListObjects, defined names, comments/notes depending on version.

`Value2`, `Formula`, and `Text` answer different questions:

- `Formula` is the formula text if present;
- `Value2` is the underlying calculated value;
- `Text` is the formatted displayed text and is closer to what the user sees.

Use all three when a task depends on formula correctness and display correctness.

## Capability map

| Capability | Native COM | CU | Preferred | Evidence/status |
|---|---:|---:|---|---|
| Attach/read active workbook/sheet | yes | window title only | native | docs-only |
| Exact cell formula/value write | yes | typing possible | native | docs-only |
| Bulk rows/tables/format operations | yes | slow/fragile | native | docs-only |
| Formula/calculation inspection | yes | visible result only | native | docs-only |
| Visible grid/rendered formatting | limited (`Text`, formats) | yes | CU + native `Text` | hybrid |
| Save/export | yes | dialogs | native only when path authorized | high risk |
| Protected view/password/macro/update prompts | limited/not safe | yes | CU + user consent | never bypass |
| Charts/pivots/objects | yes, broad | visual verification | native mutation + CU verification | docs-only |
| Coauthoring/cloud sync state | partially exposed | yes | case-by-case | validate |

Explicit native cannot-do/not-proven:

- cannot prove what is visible in the exact window, including hidden rows/columns, active sheet, occlusion, or dialogs;
- cannot safely bypass passwords/protection/permission prompts;
- COM automation can trigger macros/events or external-link behavior depending on workbook and settings; assess risk.

Explicit CU cannot-do/not-proven:

- cannot prove exact formula, underlying value, dirty state, or hidden data;
- displayed text can be rounded/formatted differently from `Value2`.

## Verification pairs

| Mutation | Same-channel readback | Opposite-channel verification | Failure meaning |
|---|---|---|---|
| COM cell value/formula write | read `Value2`, `Formula`, workbook/sheet identity | CU exact-window grid/screenshot shows expected display/no dialog | wrong sheet/cell, hidden area, calculation stale, formatted display mismatch |
| COM bulk edit | row/cell counts and spot values | CU visual spot-check | partial write/wrong range |
| COM calculate/save/export (authorized) | calculation/save/file result | filesystem evidence + CU dialog state if visible | prompt blocked, wrong path, sync/protection issue |
| CU warning/banner action | fresh CU state shows banner/dialog changed | COM workbook/calculation/link state query | UI dismissed but operation did not complete |
| CU manual cell edit | fresh CU state | COM `Formula`/`Value2` query | visible typing did not commit or wrong cell |

## Worked flow skeletons

1. **Read-only attach smoke:** user/integrator opens Excel -> attach `GetActiveObject` -> read application visibility, active workbook name/path, active sheet -> CU exact window/title matches. No mutation.
2. **Formula write:** scratch workbook -> write `A1=2`, `A2=3`, `B1==A1+A2` -> calculate -> read `B1.Value2=5`, `B1.Formula` -> CU screenshot shows displayed `5` and no warning.
3. **Bulk edit:** write bounded scratch range through COM -> verify counts/random sampled cells through COM -> CU spot-check first/last visible rows.
4. **Displayed-value mismatch:** native `Value2` correct but CU shows `#####`/rounded text -> inspect column width/number format/active sheet; fix through native formatting or report display issue.
5. **Blocked save:** COM save/export attempted only if authorized -> CU detects password/protected/sync dialog -> stop for user; do not bypass.

## Safety notes

- Attach-first for user-open work; create new instances only for owned scratch tasks.
- COM is full application automation and can mutate/overwrite files.
- Macros, external links, connections, and protected content are security-sensitive. Do not enable or bypass them.
- Ask before saving, overwriting, changing calculation mode globally, or closing Excel.

## Validation status

Docs-only skeleton. No Excel instance was launched or attached in this task. Integration validation should use a scratch workbook and test read-only attach, formula/value write, `Value2`/`Formula`/`Text` differences, bulk write, save/export authorization, and CU cross-checks.

## Sources

- Excel VBA object model reference: <https://learn.microsoft.com/en-us/office/vba/api/overview/excel/object-model>
- Excel `Range` object reference: <https://learn.microsoft.com/en-us/office/vba/api/excel.range(object)>
- Excel `Application` object reference: <https://learn.microsoft.com/en-us/office/vba/api/excel.application(object)>
