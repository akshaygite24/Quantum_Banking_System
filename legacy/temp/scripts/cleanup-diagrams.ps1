param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Write-Host "Repo root: $root"

$diagRoot = Join-Path $root 'docs/diagrams'
$svgDir   = Join-Path $diagRoot 'svg'
$pngDir   = Join-Path $diagRoot 'png'
$finalSvg = Join-Path $diagRoot 'final/svg'
$finalPng = Join-Path $diagRoot 'final/png'
$mermaid  = Join-Path $diagRoot 'mermaid'

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$archiveRoot = Join-Path $diagRoot ("archive_$stamp")
$archiveSvg  = Join-Path $archiveRoot 'svg'
$archivePng  = Join-Path $archiveRoot 'png'
$archiveMisc = Join-Path $archiveRoot 'misc'

New-Item -ItemType Directory -Force -Path $archiveRoot,$archiveSvg,$archivePng,$archiveMisc | Out-Null

# Canonical final basenames (without extension)
$finalNames = @(
  'figure_1_system_architecture',
  'figure_2_bb84_qkd_flow',
  'figure_3_otp_process',
  'figure_5_qber_vs_eve',
  'figure_5_success_vs_eve'
)

# Move extra files from svg/ except the finals
if (Test-Path $svgDir) {
  Get-ChildItem -Path $svgDir -File | ForEach-Object {
    $base = [System.IO.Path]::GetFileNameWithoutExtension($_.Name)
    if ($finalNames -notcontains $base) {
      Move-Item -Force $_.FullName -Destination (Join-Path $archiveSvg $_.Name)
    }
  }
}

# Move all files from png/ (if any); finals are already in final/png
if (Test-Path $pngDir) {
  Get-ChildItem -Path $pngDir -File | ForEach-Object {
    Move-Item -Force $_.FullName -Destination (Join-Path $archivePng $_.Name)
  }
}

# Move miscellaneous items in docs/diagrams/ that are not mermaid/final/archive/svg/png
Get-ChildItem -Path $diagRoot | ForEach-Object {
  if ($_.Name -in @('mermaid','final') -or $_.Name -like 'archive*' -or $_.Name -in @('svg','png')) { return }
  Move-Item -Force $_.FullName -Destination (Join-Path $archiveMisc $_.Name)
}

# Optionally remove empty svg/png directories after moving
foreach ($dir in @($svgDir,$pngDir)) {
  if (Test-Path $dir) {
    $hasItems = (Get-ChildItem -Path $dir -Recurse | Measure-Object).Count -gt 0
    if (-not $hasItems) { Remove-Item -Force -Recurse $dir }
  }
}

Write-Host "Cleanup complete."
Write-Host "  Final figures: $finalSvg and $finalPng"
Write-Host "  Archived extras: $archiveRoot"
Write-Host "Note: Nothing was deleted except empty folders; all non-final files were moved to archive."
