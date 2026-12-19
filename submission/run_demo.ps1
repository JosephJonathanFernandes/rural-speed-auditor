<#
.SYNOPSIS
    One-take screen-recording demo runner for rural-speed-auditor.
    Runs pytest + the full offline 3-corridor audit, then opens the interactive
    Folium map and printable PWD Audit Brief in the default browser.
#>

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Clear-Host
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  rural-speed-auditor  |  Road Safety Hackathon 2027 (Theme 01)" -ForegroundColor Cyan
Write-Host "  Offline Infrastructure-First Triage for Rural Highways" -ForegroundColor Gray
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "[1/3] Running automated test suite..." -ForegroundColor Yellow
python -m pytest tests/ -q
if ($LASTEXITCODE -ne 0) {
    Write-Error "Tests failed. Aborting demo."
    exit 1
}
Write-Host ""

Write-Host "[2/3] Auditing 3 Odisha corridors offline (budget: INR 5,00,000)..." -ForegroundColor Yellow
python audit.py --offline --corridor all --budget 500000
if ($LASTEXITCODE -ne 0) {
    Write-Error "Audit run failed. Aborting demo."
    exit 1
}
Write-Host ""

Write-Host "[3/3] Opening generated map & printable PWD Audit Brief..." -ForegroundColor Yellow
$MapN26 = Join-Path $RepoRoot "output\ghat_nh26_koraput\corridor_audit_map.html"
$MapNH55 = Join-Path $RepoRoot "output\nh55_dhenkanal_angul\corridor_audit_map.html"
$BriefNH55 = Join-Path $RepoRoot "output\nh55_dhenkanal_angul\pwd_audit_brief.html"
$Limitations = Join-Path $RepoRoot "output\nh55_dhenkanal_angul\limitations_and_validation.md"

Start-Process $MapN26
Start-Sleep -Milliseconds 600
Start-Process $MapNH55
Start-Sleep -Milliseconds 600
Start-Process $BriefNH55

Write-Host ""
Write-Host "Done! Browser tabs opened:" -ForegroundColor Green
Write-Host "  - NH-26 Ghat Map   : $MapN26"
Write-Host "  - NH-55 Map        : $MapNH55"
Write-Host "  - NH-55 PWD Brief  : $BriefNH55"
Write-Host "  - Validation Notes : $Limitations"
Write-Host "  - KML Field File   : $(Join-Path $RepoRoot 'output\nh55_dhenkanal_angul\corridor_audit.kml')"
