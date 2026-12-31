<#
.SYNOPSIS
    Runs every check in this repo and builds the programs. CI runs this same script.
.DESCRIPTION
    Stops at the first failure. Needs PowerShell 7, Blood, LLVM, git and Python on PATH.
.EXAMPLE
    pwsh tools/check.ps1
.EXAMPLE
    # Programs for x86-64 computers without AVX2, in another folder
    $env:BLOOD_CPU = "x86-64"; pwsh tools/check.ps1 -Out dist
#>
#Requires -Version 7
param(
    [string]$Out = "dist",
    # A path without spaces, because `mutant` splits its test command at them.
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Join-Path $PSScriptRoot "..")
$tools = "exrpeek", "blendpeek", "blendsweep", "framegaps", "strays", "docdrift", "branchsweep", "mutant"

Write-Host "== check, lint and test"
blood check
blood lint
blood test --engine native

Write-Host "== build into $Out"
New-Item -ItemType Directory -Force $Out | Out-Null
foreach ($t in $tools) { blood build "$t.main" -o (Join-Path $Out "$t.exe") }

Write-Host "== try the programs on repos and folders made for the purpose"
& $Python tools/verify_upkeep.py $Out

Write-Host "== talk to exrpeek as an agent would"
& $Python tools/verify_mcp.py $Out

Write-Host "== try the Houdini DLL from Python"
# Not in $Out, because it is an example and doesn't belong in a release.
New-Item -ItemType Directory -Force target | Out-Null
blood build houdini_dll --release --emit cdylib -o target/houdini_dll.dll
& $Python tools/verify_dll.py target/houdini_dll.dll

Write-Host "== check this repo with its own tools"
& (Join-Path $Out "strays.exe")
$commands = foreach ($t in $tools) { "--command"; "$t=$(Join-Path $Out "$t.exe")" }
& (Join-Path $Out "docdrift.exe") @commands

# `sha256sum -c` can't read Windows line endings.
$sums = Get-ChildItem $Out -Filter *.exe | Get-FileHash -Algorithm SHA256 |
    ForEach-Object { "$($_.Hash.ToLower())  $(Split-Path $_.Path -Leaf)`n" }
Set-Content -Path (Join-Path $Out "SHA256SUMS.txt") -Value (-join $sums) -NoNewline
Write-Host "== all checks passed. The programs and their checksums are in $Out"
