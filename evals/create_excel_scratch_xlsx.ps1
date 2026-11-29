param([string]$Path)
$ErrorActionPreference = "Stop"
$excel = New-Object -ComObject Excel.Application
$excel.DisplayAlerts = $false
try {
  $wb = $excel.Workbooks.Add()
  $ws = $wb.Worksheets.Item(1)
  $ws.Name = "proof"
  $ws.Cells.Item(1,1).Value2 = "seed"
  $wb.SaveAs($Path, 51)  # xlOpenXMLWorkbook (.xlsx)
  $wb.Close($false)
} finally {
  try { $excel.Quit() } catch {}
}
