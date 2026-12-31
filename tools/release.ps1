<#
.SYNOPSIS
    Runs every check and packs the eight programs into a zip for a GitHub release. It publishes nothing.
.DESCRIPTION
    Needs the same programs as check.ps1. The zip runs on any 64-bit Intel or AMD processor, with or without AVX2.
.EXAMPLE
    pwsh tools/release.ps1 -Version 0.1.0
#>
#Requires -Version 7
param(
    [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version,
    # Pack the files as they are, for a trial run. Don't publish the result.
    [switch]$Draft
)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Join-Path $PSScriptRoot "..")

if (-not $Draft -and (git status --porcelain)) { throw "Commit your changes first, or use -Draft for a trial run." }
$name = "blood-panel-$Version-windows-x64"
$folder = Join-Path "dist" $name
if (Test-Path $folder) { Remove-Item -Recurse $folder }

$before = $env:BLOOD_CPU
try {
    $env:BLOOD_CPU = "x86-64"
    & tools/check.ps1 -Out $folder
} finally { $env:BLOOD_CPU = $before }

foreach ($exe in Get-ChildItem $folder -Filter *.exe) {
    $said = & $exe.FullName --version
    if ($said -ne $Version) { throw "$($exe.Name) says it is version $said, not $Version." }
}

# Parts of Blood's library end up inside the programs, so its licences go along.
$blood = Join-Path (Split-Path (Get-Command blood).Source) ".."
$licences = New-Item -ItemType Directory (Join-Path $folder "licences-blood")
foreach ($file in "LICENSE", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt") { Copy-Item (Join-Path $blood $file) $licences }
Copy-Item LICENSE $folder

$zip = "$folder.zip"
Compress-Archive -Path $folder -DestinationPath $zip -Force
Write-Host "== packed $zip from $(git rev-parse --short HEAD)$(if ($Draft) { ', as a draft' })"
Write-Host (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
