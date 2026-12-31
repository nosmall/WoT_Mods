<#
.SYNOPSIS
    Builds a clean, publishable copy of WoT_AntiSpy from src\ into dist\.
.DESCRIPTION
    - Copies ONLY whitelisted files (never config.psd1, logs\, backups\).
    - Verifies: PowerShell syntax, pure ASCII in scripts, no user paths,
      no private IPv4 addresses, and optional private patterns from
      dev\private_patterns.txt (gitignored, one regex per line).
    - Produces dist\WoT_AntiSpy\ and dist\WoT_AntiSpy.zip.
    - On any failure the dist\ output is deleted and exit code is 1.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$src = Join-Path $root 'src'
$distRoot = Join-Path $root 'dist'
$out = Join-Path $distRoot 'WoT_AntiSpy'
$zip = Join-Path $distRoot 'WoT_AntiSpy.zip'
$privatePatternsFile = Join-Path $root 'dev\private_patterns.txt'

# Whitelist of files that are part of the published tool (relative to src\)
$files = @(
    'run_WoT_AntiSpy.cmd'
    'WoT_AntiSpy.ps1'
    'WoT_AntiSpy.Core.psm1'
    'config.example.psd1'
    'README.md'
    'docs\WG_TELEMETRY_ANALYSIS.md'
)
$asciiOnlyExt = @('.ps1', '.psm1', '.psd1', '.cmd')

function Write-Step([string]$msg) { Write-Host "[BUILD] $msg" }
function Fail([string]$msg) {
    Write-Host "[FAIL]  $msg" -ForegroundColor Red
    if (Test-Path -LiteralPath $distRoot) { Remove-Item -LiteralPath $distRoot -Recurse -Force }
    exit 1
}

# 1. Clean output (only inside this project)
if (Test-Path -LiteralPath $distRoot) { Remove-Item -LiteralPath $distRoot -Recurse -Force }
New-Item -ItemType Directory -Path $out -Force | Out-Null

# 2. Copy whitelisted files
foreach ($rel in $files) {
    $from = Join-Path $src $rel
    if (-not (Test-Path -LiteralPath $from)) { Fail "Missing source file: src\$rel" }
    $to = Join-Path $out $rel
    New-Item -ItemType Directory -Path (Split-Path $to -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $from -Destination $to -Force
}
Write-Step "Copied $($files.Count) whitelisted files."

# 3. Checks
$patterns = @(
    @{ Name = 'user profile path'; Regex = '(?i)C:\\Users\\(?!Public\\)[^\\\s"]+' }
    @{ Name = 'private IPv4 (RFC1918)'; Regex = '\b(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b' }
)
if (Test-Path -LiteralPath $privatePatternsFile) {
    foreach ($line in [IO.File]::ReadAllLines($privatePatternsFile)) {
        $t = $line.Trim()
        if ($t -and -not $t.StartsWith('#')) { $patterns += @{ Name = 'private pattern'; Regex = "(?i)$t" } }
    }
    Write-Step "Loaded private patterns from dev\private_patterns.txt."
}

$problems = 0
foreach ($f in Get-ChildItem -LiteralPath $out -Recurse -File) {
    $rel = $f.FullName.Substring($out.Length + 1)
    $bytes = [IO.File]::ReadAllBytes($f.FullName)
    $text = [Text.Encoding]::UTF8.GetString($bytes)

    if ($asciiOnlyExt -contains $f.Extension.ToLowerInvariant()) {
        $nonAscii = @($bytes | Where-Object { $_ -gt 127 }).Count
        if ($nonAscii -gt 0) { Write-Host "[FAIL]  $rel contains $nonAscii non-ASCII bytes" -ForegroundColor Red; $problems++ }
    }
    if ($f.Extension -in @('.ps1', '.psm1')) {
        $tokens = $null; $errors = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tokens, [ref]$errors)
        if ($errors.Count -gt 0) { Write-Host "[FAIL]  $rel has $($errors.Count) syntax error(s)" -ForegroundColor Red; $problems++ }
    }
    foreach ($p in $patterns) {
        $m = [regex]::Matches($text, $p.Regex)
        if ($m.Count -gt 0) { Write-Host "[FAIL]  $rel contains $($p.Name) ($($m.Count)x)" -ForegroundColor Red; $problems++ }
    }
}
if ($problems -gt 0) { Fail "$problems problem(s) found. Output removed." }
Write-Step 'Checks passed: syntax, ASCII, no user paths, no private IPs, no private patterns.'

# 4. Zip
Compress-Archive -Path $out -DestinationPath $zip -Force
Write-Step "Done: dist\WoT_AntiSpy\  and  dist\WoT_AntiSpy.zip"
exit 0
