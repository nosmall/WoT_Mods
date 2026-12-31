<#
.SYNOPSIS
    WoT_AntiSpy - Reversibly blocks Wargaming telemetry without breaking gameplay.
.DESCRIPTION
    Single entry-point script (uses helper module WoT_AntiSpy.Core.psm1) for Level 1
    privacy hardening of World of Tanks (EU) and Wargaming Game Center.
    Compatible with Windows PowerShell 5.1+ and PowerShell 7+. Pure ASCII output.
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [ValidateSet('Menu', 'Install', 'Uninstall', 'Status', 'LaunchGame')]
    [string]$Action = 'Menu',

    [string]$ConfigPath = '',

    [switch]$SkipNtfs,

    [switch]$ForceStopWgc
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:RepoRoot = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
    $ConfigPath = Join-Path $script:RepoRoot 'config.psd1'
}
Import-Module (Join-Path $PSScriptRoot 'WoT_AntiSpy.Core.psm1') -Force
Initialize-AntiSpyRuntime -RepoRoot $script:RepoRoot -DryRun:([bool]$WhatIfPreference)

function Show-AntiSpyStatus {
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    $paths = Get-AntiSpyPaths

    Write-Host ''
    Write-Host '=== WoT_AntiSpy Status ===' -ForegroundColor Cyan

    $wgProcs = @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -match '^(WorldOfTanks|wgc|wgc_renderer_host|WargamingErrorMonitor|cef_browser_process|cef_subprocess)$'
    })
    Write-Host ("Running WoT/WGC processes : {0}" -f $wgProcs.Count)
    if ($wgProcs.Count -gt 0) {
        $summary = ($wgProcs | Group-Object Name | ForEach-Object { "{0} x{1}" -f $_.Name, $_.Count }) -join ', '
        Write-Host ("  Details                 : {0}" -f $summary)
    }

    $hostsLines = if (Test-Path -LiteralPath $paths.HostsPath) { [System.IO.File]::ReadAllLines($paths.HostsPath) } else { @() }
    $blockedCount = 0
    foreach ($dom in $Config['WgTelemetryDomains']) {
        $pat = '^\s*0\.0\.0\.0\s+' + [regex]::Escape($dom) + '(\s|$)'
        if ($hostsLines | Where-Object { $_ -match $pat }) { $blockedCount++ }
    }
    Write-Host ("Hosts WG domains blocked  : {0}/{1}" -f $blockedCount, $Config['WgTelemetryDomains'].Count)

    $prefix = $Config['FirewallRulePrefix']
    $fwRules = @(Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like "$prefix*" -and $_.Enabled -eq 'True' })
    Write-Host ("FW WoT_AntiSpy rules      : {0}" -f $fwRules.Count)

    $openInbound = Get-InboundRulesForApps -AppPaths @(
        (Join-Path $Config['WgcDir'] 'wgc.exe'),
        (Join-Path $Config['WotDir'] 'win64\WorldOfTanks.exe')
    )
    Write-Host ("FW Inbound Allow (WoT/WGC): {0}" -f $openInbound.Count)

    $runProp = Get-ItemProperty -LiteralPath $paths.RunKeyPath -Name $paths.RunValueName -ErrorAction SilentlyContinue
    Write-Host ("WGC HKCU Run autostart    : {0}" -f $(if ($null -ne $runProp) { 'PRESENT' } else { 'ABSENT' }))

    $prefsPath = Join-Path $Config['WgcDir'] 'preferences.xml'
    if (Test-Path -LiteralPath $prefsPath) {
        try {
            [xml]$doc = Get-Content -LiteralPath $prefsPath -Raw -Encoding UTF8 -ErrorAction Stop
            $fields = @(
                @{ Label = 'WGC exit_on_close        '; XPath = '/protocol/application/user_interface/exit_on_close' },
                @{ Label = 'WGC background_install   '; XPath = '/protocol/application/games_manager/background_installation' },
                @{ Label = 'WGC auto_update          '; XPath = '/protocol/application/games_manager/games/game/auto_update' },
                @{ Label = 'WGC upcoming_updates     '; XPath = '/protocol/application/upcoming_updates/enabled' }
            )
            foreach ($f in $fields) {
                $node = $doc.SelectSingleNode($f.XPath)
                Write-Host ("{0} : {1}" -f $f.Label, $(if ($node) { $node.InnerText } else { 'n/a' }))
            }
        } catch {
            Write-Host ("WGC preferences.xml       : ERROR ({0})" -f $_.Exception.Message)
        }
    }

    Write-Host 'NTFS Deny Write (Everyone):'
    foreach ($dir in (Get-TargetReportDirectories -Config $Config)) {
        if (-not (Test-Path -LiteralPath $dir)) {
            Write-Host ("  [MISSING] {0}" -f $dir)
            continue
        }
        $acl = Get-Acl -LiteralPath $dir -ErrorAction SilentlyContinue
        $hasDeny = $false
        if ($null -ne $acl) {
            foreach ($ace in $acl.Access) {
                $sidVal = $null
                try { $sidVal = $ace.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value } catch {}
                if ($ace.AccessControlType -eq 'Deny' -and $sidVal -eq 'S-1-1-0') {
                    $hasDeny = $true
                    break
                }
            }
        }
        Write-Host ("  [{0}] {1}" -f $(if ($hasDeny) { 'BLOCKED' } else { 'OPEN   ' }), $dir)
    }
    Write-Host ''
}

function Start-WoTDirect {
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    $wotExe = Join-Path $Config['WotDir'] 'win64\WorldOfTanks.exe'
    if (-not (Test-Path -LiteralPath $wotExe)) {
        throw "WorldOfTanks.exe not found: $wotExe"
    }
    Write-Log "Launching World of Tanks directly: $wotExe"
    Start-Process -FilePath $wotExe -WorkingDirectory (Split-Path $wotExe -Parent)
}

function Invoke-Install {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(Mandatory = $true)][hashtable]$Config,
        [switch]$NoNtfs,
        [switch]$ForceStop
    )
    $dry = [bool]$WhatIfPreference
    Set-AntiSpyDryRun -Enabled $dry
    $state = Get-StateBackup
    try {
        Set-HostsTelemetryBlock -Config $Config -WhatIf:$dry
        Set-FirewallProtection -Config $Config -State $state -WhatIf:$dry
        Set-WgcHardening -Config $Config -State $state -ForceStop:$ForceStop -WhatIf:$dry
        Set-NtfsFolderBlock -Config $Config -Skip:$NoNtfs -WhatIf:$dry
        Clear-CefDohCache -Config $Config -WhatIf:$dry
    } finally {
        # Always persist rollback state, even if a later step fails
        Save-StateBackup -State $state -WhatIf:$dry
    }
    Write-Log 'Install completed.'
}

function Invoke-Uninstall {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(Mandatory = $true)][hashtable]$Config,
        [switch]$ForceStop
    )
    $dry = [bool]$WhatIfPreference
    Set-AntiSpyDryRun -Enabled $dry
    $state = Get-StateBackup
    try {
        Remove-HostsTelemetryBlock -Config $Config -WhatIf:$dry
        Remove-FirewallProtection -Config $Config -State $state -WhatIf:$dry
        Restore-WgcHardening -Config $Config -State $state -ForceStop:$ForceStop -WhatIf:$dry
        Remove-NtfsFolderBlock -Config $Config -WhatIf:$dry
    } finally {
        Save-StateBackup -State $state -WhatIf:$dry
    }
    Write-Log 'Uninstall / rollback completed.'
}

function Read-WgcStopConfirmation {
    param([Parameter(Mandatory = $true)][string]$Verb)
    if (@(Get-RunningWgcProcesses).Count -gt 0) {
        $ans = Read-Host "WGC is running. Stop WGC now to $Verb preferences.xml safely? [Y/N]"
        return ($ans -match '^[Yy]$')
    }
    return $false
}

function Show-InteractiveMenu {
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    while ($true) {
        Write-Host ''
        Write-Host '========================================================' -ForegroundColor Cyan
        Write-Host '  WoT_AntiSpy - Wargaming Telemetry Blocker (Level 1)' -ForegroundColor Cyan
        Write-Host '========================================================' -ForegroundColor Cyan
        Write-Host '  [1] Install protection (Hosts + FW + WGC + NTFS)'
        Write-Host '  [2] Install protection WITHOUT NTFS folder lock'
        Write-Host '  [3] Uninstall / Full Rollback'
        Write-Host '  [4] Show current protection status'
        Write-Host '  [5] Dry-Run Install (-WhatIf preview)'
        Write-Host '  [6] Launch World of Tanks directly (without WGC)'
        Write-Host '  [0] Exit'
        Write-Host ''
        $choice = Read-Host 'Select option'
        switch ($choice) {
            '1' { Invoke-Install -Config $Config -ForceStop:(Read-WgcStopConfirmation -Verb 'update') }
            '2' { Invoke-Install -Config $Config -NoNtfs -ForceStop:(Read-WgcStopConfirmation -Verb 'update') }
            '3' { Invoke-Uninstall -Config $Config -ForceStop:(Read-WgcStopConfirmation -Verb 'restore') }
            '4' { Show-AntiSpyStatus -Config $Config }
            '5' {
                $prevDry = [bool]$WhatIfPreference
                try {
                    Invoke-Install -Config $Config -WhatIf
                } finally {
                    Set-AntiSpyDryRun -Enabled $prevDry
                }
            }
            '6' { Start-WoTDirect -Config $Config }
            '0' { return }
            default { Write-Log "Invalid option: $choice" 'WARN' }
        }
    }
}

# --- Main entry point ---
try {
    $config = Import-AntiSpyConfig -Path $ConfigPath -WhatIf:$WhatIfPreference
    $isAdmin = Test-IsAdministrator

    if ($Action -in @('Install', 'Uninstall', 'Menu') -and -not $isAdmin) {
        if ($WhatIfPreference) {
            Write-Log 'Not running as Administrator; continuing in -WhatIf simulation mode.' 'WARN'
        } elseif ($Action -ne 'Menu') {
            Write-Log 'Administrator privileges are required for Install/Uninstall.' 'ERROR'
            exit 1
        } else {
            Write-Log 'Not running as Administrator. Use run_WoT_AntiSpy.cmd for elevation.' 'WARN'
        }
    }

    switch ($Action) {
        'Status'     { Show-AntiSpyStatus -Config $config }
        'LaunchGame' { Start-WoTDirect -Config $config }
        'Install'    { Invoke-Install -Config $config -NoNtfs:$SkipNtfs -ForceStop:$ForceStopWgc -WhatIf:$WhatIfPreference }
        'Uninstall'  { Invoke-Uninstall -Config $config -ForceStop:$ForceStopWgc -WhatIf:$WhatIfPreference }
        'Menu'       { Show-InteractiveMenu -Config $config }
    }
    exit 0
} catch {
    Write-Log ("Unhandled error: {0}" -f $_.Exception.Message) 'ERROR'
    exit 1
}

