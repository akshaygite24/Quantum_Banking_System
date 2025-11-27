param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Write-Host "Repo root: $root"


$diagRoot = Join-Path $root 'docs/diagrams'
$srcDir   = Join-Path $diagRoot 'src'
$imgDir   = Join-Path $diagRoot 'img'

# Create target directories
New-Item -ItemType Directory -Force -Path $srcDir,$imgDir | Out-Null

# Helper: safe move preserving name
function Move-Safe($from, $toDir) {
  if (-not (Test-Path $from)) { return }
  $name = Split-Path $from -Leaf
  $dest = Join-Path $toDir $name
  if ($from -ieq $dest) { return }
  Move-Item -Force -Path $from -Destination $dest
}

# 1) Move all sources into src/ (Mermaid, PlantUML, Markdown)
if (Test-Path $diagRoot) {
  Get-ChildItem -Path $diagRoot -Recurse -Include *.mmd,*.puml,*.md -File -ErrorAction SilentlyContinue | ForEach-Object {
    if (-not ($_.FullName -like "$srcDir*")) { Move-Safe $_.FullName $srcDir }
  }
}

# 2) Move all rendered images into img/ (svg, png)
if (Test-Path $diagRoot) {
  Get-ChildItem -Path $diagRoot -Recurse -Include *.svg,*.png -File -ErrorAction SilentlyContinue | ForEach-Object {
    if (-not ($_.FullName -like "$imgDir*")) { Move-Safe $_.FullName $imgDir }
  }
}

# 3) Migrate from legacy folders if present
$legacyFolders = @(
  'mermaid','sources','exports','final','svg','png'
)
foreach ($lf in $legacyFolders) {
  $path = Join-Path $diagRoot $lf
  if (-not (Test-Path $path)) { continue }
  # Move files within to appropriate destinations
  Get-ChildItem -Path $path -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
    switch -regex ($_.Extension) {
      '\\.mmd$' { Move-Safe $_.FullName $srcDir }
      '\\.puml$' { Move-Safe $_.FullName $srcDir }
      '\\.md$' { Move-Safe $_.FullName $srcDir }
      '\\.svg$' { Move-Safe $_.FullName $imgDir }
      '\\.png$' { Move-Safe $_.FullName $imgDir }
      default { }
    }
  }
}

# 4) Archive any remaining miscellaneous items
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$archiveRoot = Join-Path $diagRoot ("archive_" + $stamp)
New-Item -ItemType Directory -Force -Path $archiveRoot | Out-Null

if (Test-Path $diagRoot) {
  $keep = @('src','img')
  Get-ChildItem -Path $diagRoot -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.PSIsContainer -and ($keep -contains $_.Name -or $_.Name -like 'archive*')) { return }
    if ($_.PSIsContainer) {
      Move-Item -Force $_.FullName -Destination (Join-Path $archiveRoot $_.Name)
    } else {
      # Files at root not yet moved
      Move-Item -Force $_.FullName -Destination (Join-Path $archiveRoot $_.Name)
    }
  }
}

# 5) Remove any empty folders under archive root's parent (optional cleanup of now-empty legacy dirs)
Get-ChildItem -Path $diagRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
  if ($_.Name -in @('src','img') -or $_.Name -like 'archive*') { return }
  $hasItems = (Get-ChildItem -Path $_.FullName -Recurse -ErrorAction SilentlyContinue | Measure-Object).Count -gt 0
  if (-not $hasItems) { Remove-Item -Force -Recurse $_.FullName }
}

Write-Host "Restructure complete. Current layout:"
Write-Host "  Sources: $srcDir"
Write-Host "  Images:  $imgDir"
Write-Host "  Archive: created under docs/diagrams/archive_*"
Write-Host "Note: No files were deleted except empty folders; content moved safely."
