param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Write-Host "Repo root: $root"

$exportsSvg = Join-Path $root 'docs/diagrams/exports/svg'
$exportsPng = Join-Path $root 'docs/diagrams/exports/png'
$finalSvg   = Join-Path $root 'docs/diagrams/final/svg'
$finalPng   = Join-Path $root 'docs/diagrams/final/png'

New-Item -ItemType Directory -Force -Path $finalSvg | Out-Null
New-Item -ItemType Directory -Force -Path $finalPng | Out-Null

# List of canonical final figure basenames (without extension)
$finalNames = @(
  'figure_1_system_architecture',
  'figure_2_bb84_qkd_flow',
  'figure_3_otp_process',
  'figure_5_qber_vs_eve',
  'figure_5_success_vs_eve'
)

foreach ($name in $finalNames) {
  $svg = Join-Path $exportsSvg ("$name.svg")
  $png = Join-Path $exportsPng ("$name.png")
  if (Test-Path $svg) { Copy-Item -Force $svg -Destination (Join-Path $finalSvg (Split-Path $svg -Leaf)) }
  if (Test-Path $png) { Copy-Item -Force $png -Destination (Join-Path $finalPng (Split-Path $png -Leaf)) }
}

Write-Host "Final figures copied to:"
Write-Host "  SVG: $finalSvg"
Write-Host "  PNG: $finalPng"

Write-Host "Note: This script does not delete anything. You can safely clean up other files later if desired."
