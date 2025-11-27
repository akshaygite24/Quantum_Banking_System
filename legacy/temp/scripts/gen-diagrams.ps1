param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Write-Host "Repo root: $root"

$mermaidDir = Join-Path $root 'docs/diagrams/src'
$outSvg     = Join-Path $root 'docs/diagrams/img'
$outPng     = $outSvg

New-Item -ItemType Directory -Force -Path $outSvg | Out-Null
New-Item -ItemType Directory -Force -Path $outPng | Out-Null

# Render all Mermaid files to SVG and PNG (temporary via npx, no global install)
$mmdFiles = Get-ChildItem -Path $mermaidDir -Filter '*.mmd' -File -ErrorAction SilentlyContinue
if ($mmdFiles) {
  foreach ($mmd in $mmdFiles) {
    Write-Host "Rendering: $($mmd.Name)"
    $base = [System.IO.Path]::GetFileNameWithoutExtension($mmd.Name)
    $inPath = $mmd.FullName
    $outSvgPath = Join-Path $outSvg "$base.svg"
    $outPngPath = Join-Path $outPng "$base.png"
    npx -y @mermaid-js/mermaid-cli -i "$inPath" -o "$outSvgPath"
    npx -y @mermaid-js/mermaid-cli -i "$inPath" -o "$outPngPath"
  }
} else {
  Write-Host "No Mermaid files found in $mermaidDir"
}

# Render all PlantUML files to SVG and PNG by POSTing raw text to PlantUML public server (no Java, no Kroki)
$pumlFiles = Get-ChildItem -Path $mermaidDir -Filter '*.puml' -File -ErrorAction SilentlyContinue
if ($pumlFiles) {
  foreach ($puml in $pumlFiles) {
    $base = [System.IO.Path]::GetFileNameWithoutExtension($puml.Name)
    $inPath = $puml.FullName
    $outSvgPath = Join-Path $outSvg "$base.svg"
    $outPngPath = Join-Path $outPng "$base.png"

    $source = Get-Content -Path $inPath -Raw -Encoding UTF8
    Write-Host "Rendering (PlantUML via plantuml.com POST): $($puml.Name)"

    $maxAttempts = 3
    for ($i = 1; $i -le $maxAttempts; $i++) {
      try {
        Invoke-WebRequest -Uri 'https://www.plantuml.com/plantuml/svg' -Method Post -Body $source -ContentType 'text/plain; charset=utf-8' -OutFile $outSvgPath -TimeoutSec 60
        Invoke-WebRequest -Uri 'https://www.plantuml.com/plantuml/png' -Method Post -Body $source -ContentType 'text/plain; charset=utf-8' -OutFile $outPngPath -TimeoutSec 60
        break
      } catch {
        if ($i -eq $maxAttempts) {
          Write-Warning "Failed to render $($puml.Name) via plantuml.com after $maxAttempts attempts: $($_.Exception.Message)"
        } else {
          Start-Sleep -Seconds (2 * $i)
        }
      }
    }

    Start-Sleep -Milliseconds 200
  }
} else {
  Write-Host "No PlantUML files found in $mermaidDir"
}

# Generate experimental result figures (both SVG and PNG)
$plotScript = Join-Path $root 'scripts/plot_experimental_results.py'
if (Test-Path $plotScript) {
  Write-Host "Generating experimental result plots..."
  python "$plotScript"
}

Write-Host "Diagrams written to: $outSvg"
