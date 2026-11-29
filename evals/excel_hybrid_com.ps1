param([string]$Action, [string]$Value = "", [string]$OutFile = "")
$ErrorActionPreference = "Stop"
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$wb = $excel.ActiveWorkbook
$ws = $wb.ActiveSheet
$result = [ordered]@{ ok = $true; action = $Action }
if ($Action -eq "write_a1") {
  $ws.Cells.Item(1,1).Value2 = $Value
  $ws.Cells.Item(1,1).Select() | Out-Null
  $excel.Calculate()
} elseif ($Action -eq "write_semantics") {
  $ws.Range("B1").Formula = "=LEN(A1)"
  $ws.Range("C1").Value2 = 0.125
  $ws.Range("C1").NumberFormat = "0.0%"
  $excel.Calculate()
} elseif ($Action -eq "select_d5") {
  $ws.Cells.Item(5,4).Select() | Out-Null
} elseif ($Action -eq "scan") {
} elseif ($Action -eq "close") {
  $excel.DisplayAlerts = $false
  try { if ($wb -ne $null) { $wb.Close($false) } } catch {}
  try { $excel.Quit() } catch {}
  exit 0
} else { throw "unknown action $Action" }
$cells = @()
foreach ($row in 1..12) { foreach ($col in 1..8) {
  $v = $ws.Cells.Item($row,$col).Value2
  if ($null -ne $v -and "$v" -ne "") { $cells += "R${row}C${col}=$v" }
}}
$result.processId = $excel.ProcessId
$result.workbook = $wb.Name
$result.sheet = $ws.Name
$result.activeCell = $excel.ActiveCell.Address($false,$false)
$result.a1Value = "$($ws.Cells.Item(1,1).Value2)"
$result.a1Text = "$($ws.Cells.Item(1,1).Text)"
$result.b1Formula = [string]$ws.Range("B1").Formula
$result.b1Value = [string]$ws.Range("B1").Value2
$result.b1Text = [string]$ws.Range("B1").Text
$result.c1Value = [string]$ws.Range("C1").Value2
$result.c1Text = [string]$ws.Range("C1").Text
$result.cells = ($cells -join "; ")
$json = $result | ConvertTo-Json -Compress
if ($OutFile) { [System.IO.File]::WriteAllText($OutFile, $json) } else { Write-Output $json }
