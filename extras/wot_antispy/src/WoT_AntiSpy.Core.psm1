# WoT_AntiSpy.Core.psm1 - Core helpers for WoT_AntiSpy (PowerShell 5.1+, pure ASCII)
Set-StrictMode -Version Latest

$script:RepoRoot = $null
$script:LogsDir = $null
$script:BackupsDir = $null
$script:LogFile = $null
$script:StateFile = $null
$script:HostsBackupFile = $null
$script:WgcPrefsBackupFile = $null
$script:HostsPath = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
$script:RunKeyPath = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$script:RunValueName = 'Wargaming.net Game Center'
$script:LegacyHostsEntry = '0.0.0.0 cat.wargaming.net'
$script:EveryoneSid = '*S-1-1-0'
$script:MaxLogSizeKB = 1024
$script:LogRetentionCount = 5
$script:IsDryRun = $false
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Initialize-AntiSpyRuntime {
    param(
        [Parameter(Mandatory = $true)][string]$RepoRoot,
        [switch]$DryRun
    )
    $script:RepoRoot = $RepoRoot
    $script:LogsDir = Join-Path $RepoRoot 'logs'
    $script:BackupsDir = Join-Path $RepoRoot 'backups'
    $script:LogFile = Join-Path $script:LogsDir 'WoT_AntiSpy.log'
    $script:StateFile = Join-Path $script:BackupsDir 'state.json'
    $script:HostsBackupFile = Join-Path $script:BackupsDir 'hosts.bak'
    $script:WgcPrefsBackupFile = Join-Path $script:BackupsDir 'wgc_preferences.xml.bak'
    $script:IsDryRun = [bool]$DryRun
}

function Set-AntiSpyDryRun {
    param([Parameter(Mandatory = $true)][bool]$Enabled)
    $script:IsDryRun = $Enabled
}

function Get-AntiSpyPaths {
    return [PSCustomObject]@{
        HostsPath          = $script:HostsPath
        RunKeyPath         = $script:RunKeyPath
        RunValueName       = $script:RunValueName
        StateFile          = $script:StateFile
        HostsBackupFile    = $script:HostsBackupFile
        WgcPrefsBackupFile = $script:WgcPrefsBackupFile
    }
}

function Ensure-Directory {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { New-Item -ItemType Directory -Path $Path -Force | Out-Null }
}

function Rotate-LogIfNeeded {
    if (-not (Test-Path -LiteralPath $script:LogFile)) { return }
    $item = Get-Item -LiteralPath $script:LogFile -ErrorAction SilentlyContinue
    if ($null -eq $item -or $item.Length -lt ($script:MaxLogSizeKB * 1024)) { return }
    $archive = Join-Path $script:LogsDir ('WoT_AntiSpy_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
    Move-Item -LiteralPath $script:LogFile -Destination $archive -Force -ErrorAction SilentlyContinue
    $oldLogs = @(Get-ChildItem -LiteralPath $script:LogsDir -Filter 'WoT_AntiSpy_*.log' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending)
    if ($oldLogs.Count -gt $script:LogRetentionCount) {
        $oldLogs | Select-Object -Skip $script:LogRetentionCount | Remove-Item -Force -ErrorAction SilentlyContinue
    }
}

function Write-Log {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateSet('INFO', 'WARN', 'ERROR')][string]$Level = 'INFO'
    )
    $line = '[{0}] [{1}] {2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Level, $Message
    switch ($Level) {
        'WARN'  { Write-Host $line -ForegroundColor Yellow }
        'ERROR' { Write-Host $line -ForegroundColor Red }
        default { Write-Host $line }
    }
    if (-not $script:IsDryRun -and -not [string]::IsNullOrWhiteSpace($script:LogFile)) {
        try {
            Ensure-Directory -Path $script:LogsDir
            Rotate-LogIfNeeded
            [System.IO.File]::AppendAllText($script:LogFile, $line + [Environment]::NewLine, $script:Utf8NoBom)
        } catch {}
    }
}

function Test-IsAdministrator {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Import-AntiSpyConfig {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][string]$Path)
    $examplePath = Join-Path $script:RepoRoot 'config.example.psd1'
    $loadPath = $Path
    if (-not (Test-Path -LiteralPath $Path)) {
        if (-not (Test-Path -LiteralPath $examplePath)) {
            throw "Configuration file not found: $Path (template missing: $examplePath)"
        }
        if ($PSCmdlet.ShouldProcess($Path, 'Create config.psd1 from config.example.psd1')) {
            Copy-Item -LiteralPath $examplePath -Destination $Path -Force
            Write-Log "Created config file from template: $Path"
        } else {
            Write-Log "Using template config for simulation: $examplePath" 'WARN'
            $loadPath = $examplePath
        }
    }
    $cfg = Import-PowerShellDataFile -Path $loadPath
    foreach ($key in @('WotDir', 'WgcDir', 'FirewallRulePrefix', 'HostsMarkerStart', 'HostsMarkerEnd', 'WgTelemetryDomains', 'DohRemoteIps', 'DohPorts')) {
        if (-not $cfg.ContainsKey($key)) { throw "Missing required config key '$key' in $loadPath" }
    }
    if ($cfg.ContainsKey('MaxLogSizeKB')) { $script:MaxLogSizeKB = [int]$cfg['MaxLogSizeKB'] }
    if ($cfg.ContainsKey('LogRetentionCount')) { $script:LogRetentionCount = [int]$cfg['LogRetentionCount'] }
    return $cfg
}

function Get-StateBackup {
    if (Test-Path -LiteralPath $script:StateFile) {
        try {
            $raw = Get-Content -LiteralPath $script:StateFile -Raw -Encoding UTF8
            if (-not [string]::IsNullOrWhiteSpace($raw)) {
                $obj = $raw | ConvertFrom-Json
                return [PSCustomObject]@{
                    OriginalRunValue         = $obj.OriginalRunValue
                    DisabledInboundRuleNames = @($obj.DisabledInboundRuleNames | Where-Object { $_ })
                    WgcPrefsBackupPath       = $obj.WgcPrefsBackupPath
                    SavedAt                  = $obj.SavedAt
                }
            }
        } catch {
            Write-Log "Failed to read state backup, starting fresh: $($_.Exception.Message)" 'WARN'
        }
    }
    return [PSCustomObject]@{ OriginalRunValue = $null; DisabledInboundRuleNames = @(); WgcPrefsBackupPath = $null; SavedAt = $null }
}

function Save-StateBackup {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)]$State)
    $State.SavedAt = Get-Date -Format 'o'
    if ($PSCmdlet.ShouldProcess($script:StateFile, 'Save rollback state backup')) {
        Ensure-Directory -Path $script:BackupsDir
        [System.IO.File]::WriteAllText($script:StateFile, ($State | ConvertTo-Json -Depth 4), $script:Utf8NoBom)
        Write-Log "Saved rollback state: $($script:StateFile)"
    }
}

function Get-FilteredHostsLines {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][AllowEmptyString()][string[]]$Lines,
        [Parameter(Mandatory = $true)][string]$MarkerStart,
        [Parameter(Mandatory = $true)][string]$MarkerEnd
    )
    $result = New-Object System.Collections.Generic.List[string]
    $inside = $false
    foreach ($line in $Lines) {
        $t = $line.Trim()
        if ($t -eq $MarkerStart) { $inside = $true; continue }
        if ($t -eq $MarkerEnd) { $inside = $false; continue }
        if ($inside -or $t -ieq $script:LegacyHostsEntry) { continue }
        [void]$result.Add($line)
    }
    return ,$result
}

function Set-HostsTelemetryBlock {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    if (-not $Config['EnableHostsBlock']) { Write-Log 'Hosts block disabled in config, skipping.'; return }
    if (-not (Test-Path -LiteralPath $script:HostsPath)) { Write-Log "Hosts file not found: $($script:HostsPath)" 'WARN'; return }
    if (-not (Test-Path -LiteralPath $script:HostsBackupFile)) {
        if ($PSCmdlet.ShouldProcess($script:HostsBackupFile, 'Backup original hosts file')) {
            Ensure-Directory -Path $script:BackupsDir
            Copy-Item -LiteralPath $script:HostsPath -Destination $script:HostsBackupFile -Force
            Write-Log "Backed up hosts file to $($script:HostsBackupFile)"
        }
    }
    $clean = Get-FilteredHostsLines -Lines ([System.IO.File]::ReadAllLines($script:HostsPath)) -MarkerStart $Config['HostsMarkerStart'] -MarkerEnd $Config['HostsMarkerEnd']
    while ($clean.Count -gt 0 -and [string]::IsNullOrWhiteSpace($clean[$clean.Count - 1])) { $clean.RemoveAt($clean.Count - 1) }
    if ($clean.Count -gt 0) { [void]$clean.Add('') }
    [void]$clean.Add($Config['HostsMarkerStart'])
    foreach ($dom in $Config['WgTelemetryDomains']) { [void]$clean.Add(('0.0.0.0 {0}' -f $dom)) }
    [void]$clean.Add($Config['HostsMarkerEnd'])
    if ($PSCmdlet.ShouldProcess($script:HostsPath, "Write $($Config['WgTelemetryDomains'].Count) WG telemetry domain entries")) {
        [System.IO.File]::WriteAllLines($script:HostsPath, $clean.ToArray(), $script:Utf8NoBom)
        Write-Log "Updated hosts file with $($Config['WgTelemetryDomains'].Count) WG telemetry domains."
    }
    if ($PSCmdlet.ShouldProcess('DNS Client Cache', 'Clear-DnsClientCache')) {
        Clear-DnsClientCache
        Write-Log 'Cleared DNS client cache.'
    }
}

function Remove-HostsTelemetryBlock {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    if (-not (Test-Path -LiteralPath $script:HostsPath)) { return }
    $clean = Get-FilteredHostsLines -Lines ([System.IO.File]::ReadAllLines($script:HostsPath)) -MarkerStart $Config['HostsMarkerStart'] -MarkerEnd $Config['HostsMarkerEnd']
    while ($clean.Count -gt 0 -and [string]::IsNullOrWhiteSpace($clean[$clean.Count - 1])) { $clean.RemoveAt($clean.Count - 1) }
    if ($PSCmdlet.ShouldProcess($script:HostsPath, 'Remove WoT_AntiSpy block and legacy cat.wargaming.net entry')) {
        [System.IO.File]::WriteAllLines($script:HostsPath, $clean.ToArray(), $script:Utf8NoBom)
        Write-Log 'Removed WoT_AntiSpy entries from hosts file.'
    }
    if ($PSCmdlet.ShouldProcess('DNS Client Cache', 'Clear-DnsClientCache')) {
        Clear-DnsClientCache
        Write-Log 'Cleared DNS client cache.'
    }
}

function Get-InboundRulesForApps {
    param([Parameter(Mandatory = $true)][string[]]$AppPaths)
    $norm = @($AppPaths | ForEach-Object { $_.ToLowerInvariant() })
    $matched = New-Object System.Collections.Generic.List[object]
    $rules = Get-NetFirewallRule -Direction Inbound -Action Allow -ErrorAction SilentlyContinue | Where-Object { $_.Enabled -eq 'True' }
    foreach ($rule in $rules) {
        $af = $rule | Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue
        if ($null -ne $af -and -not [string]::IsNullOrWhiteSpace($af.Program) -and ($norm -contains $af.Program.ToLowerInvariant())) {
            [void]$matched.Add($rule)
        }
    }
    return ,$matched
}

function Set-FirewallProtection {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config, [Parameter(Mandatory = $true)]$State)
    $prefix = $Config['FirewallRulePrefix']
    $oldRules = @(Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like "$prefix*" })
    if ($oldRules.Count -gt 0 -and $PSCmdlet.ShouldProcess("$($oldRules.Count) existing firewall rules ($prefix*)", 'Remove for idempotent reinstall')) {
        $oldRules | Remove-NetFirewallRule -ErrorAction SilentlyContinue
        Write-Log "Removed $($oldRules.Count) previous firewall rules with prefix '$prefix'."
    }
    if ($Config['EnableFirewallErrorMonitorBlock']) {
        $monitors = @(
            @{ Name = "$prefix - Block WoT ErrorMonitor"; Path = (Join-Path $Config['WotDir'] 'win64\WargamingErrorMonitor.exe') },
            @{ Name = "$prefix - Block WGC ErrorMonitor"; Path = (Join-Path $Config['WgcDir'] 'WargamingErrorMonitor.exe') }
        )
        foreach ($m in $monitors) {
            if (-not (Test-Path -LiteralPath $m.Path)) { Write-Log "Executable not found (skipping FW rule): $($m.Path)" 'WARN'; continue }
            if ($PSCmdlet.ShouldProcess($m.Name, "New outbound Block rule for $($m.Path)")) {
                New-NetFirewallRule -DisplayName $m.Name -Direction Outbound -Action Block -Program $m.Path -Profile Any -Enabled True | Out-Null
                Write-Log "Created FW rule: $($m.Name)"
            }
        }
    }
    if ($Config['EnableFirewallDohBlock']) {
        $cefApps = @(
            @{ Tag = 'WoT CEF Browser';    Path = (Join-Path $Config['WotDir'] 'win64\cef_browser_process.exe') },
            @{ Tag = 'WoT CEF Subprocess'; Path = (Join-Path $Config['WotDir'] 'win64\cef_subprocess.exe') },
            @{ Tag = 'WGC Renderer Host';  Path = (Join-Path $Config['WgcDir'] 'dlls\wgc_renderer_host.exe') },
            @{ Tag = 'WGC Main';           Path = (Join-Path $Config['WgcDir'] 'wgc.exe') }
        )
        foreach ($app in $cefApps) {
            if (-not (Test-Path -LiteralPath $app.Path)) { Write-Log "Executable not found (skipping DoH rule): $($app.Path)" 'WARN'; continue }
            foreach ($proto in @('TCP', 'UDP')) {
                $rName = '{0} - Block DoH {1} ({2})' -f $prefix, $proto, $app.Tag
                if ($PSCmdlet.ShouldProcess($rName, "New outbound Block $proto rule for DoH IPs/ports")) {
                    New-NetFirewallRule -DisplayName $rName -Direction Outbound -Action Block -Protocol $proto `
                        -Program $app.Path -RemoteAddress $Config['DohRemoteIps'] -RemotePort $Config['DohPorts'] -Profile Any -Enabled True | Out-Null
                    Write-Log "Created FW rule: $rName"
                }
            }
        }
    }
    if ($Config['DisableInboundP2PRules']) {
        $inbound = Get-InboundRulesForApps -AppPaths @((Join-Path $Config['WgcDir'] 'wgc.exe'), (Join-Path $Config['WotDir'] 'win64\WorldOfTanks.exe'))
        $saved = New-Object System.Collections.Generic.List[string]
        foreach ($n in @($State.DisabledInboundRuleNames)) { if (-not [string]::IsNullOrWhiteSpace($n) -and -not $saved.Contains($n)) { [void]$saved.Add($n) } }
        foreach ($rule in $inbound) {
            if ($PSCmdlet.ShouldProcess($rule.DisplayName, "Disable inbound Allow rule ($($rule.Name))")) {
                Disable-NetFirewallRule -Name $rule.Name
                if (-not $saved.Contains($rule.Name)) { [void]$saved.Add($rule.Name) }
                Write-Log "Disabled inbound rule: $($rule.DisplayName) ($($rule.Name))"
            }
        }
        $State.DisabledInboundRuleNames = $saved.ToArray()
    }
}

function Remove-FirewallProtection {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config, [Parameter(Mandatory = $true)]$State)
    $prefix = $Config['FirewallRulePrefix']
    $rules = @(Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like "$prefix*" })
    if ($rules.Count -gt 0) {
        if ($PSCmdlet.ShouldProcess("$($rules.Count) firewall rules ($prefix*)", 'Remove firewall rules')) {
            $rules | Remove-NetFirewallRule -ErrorAction SilentlyContinue
            Write-Log "Removed $($rules.Count) firewall rules with prefix '$prefix'."
        }
    } else {
        Write-Log "No firewall rules found with prefix '$prefix'."
    }
    $stillDisabled = @()
    foreach ($rn in @($State.DisabledInboundRuleNames)) {
        if ([string]::IsNullOrWhiteSpace($rn)) { continue }
        $existing = Get-NetFirewallRule -Name $rn -ErrorAction SilentlyContinue
        if ($null -eq $existing) { Write-Log "Previously disabled inbound rule no longer exists: $rn" 'WARN'; continue }
        if ($PSCmdlet.ShouldProcess($existing.DisplayName, "Re-enable inbound rule ($rn)")) {
            Enable-NetFirewallRule -Name $rn
            Write-Log "Re-enabled inbound rule: $($existing.DisplayName) ($rn)"
        } else { $stillDisabled += $rn }
    }
    if (-not $WhatIfPreference) { $State.DisabledInboundRuleNames = $stillDisabled }
}

function Get-RunningWgcProcesses {
    return @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('wgc', 'wgc_renderer_host') })
}

function Stop-WgcProcessesIfRequested {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([switch]$AllowStop)
    $procs = @(Get-RunningWgcProcesses)
    if ($procs.Count -eq 0) { return $true }
    if (-not $AllowStop) {
        Write-Log "WGC is currently running ($($procs.Count) process(es)). Use -ForceStopWgc or close WGC first so preferences.xml is not overwritten." 'WARN'
        return $false
    }
    foreach ($p in $procs) {
        if ($PSCmdlet.ShouldProcess("$($p.Name) (PID $($p.Id))", 'Stop process')) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
            Write-Log "Stopped process: $($p.Name) (PID $($p.Id))"
        }
    }
    if (-not $WhatIfPreference) { Start-Sleep -Seconds 2 }
    return (@(Get-RunningWgcProcesses).Count -eq 0) -or [bool]$WhatIfPreference
}

function Set-WgcHardening {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config, [Parameter(Mandatory = $true)]$State, [switch]$ForceStop)
    if (-not $Config['DisableWgcAutostartAndBackground']) { Write-Log 'WGC hardening disabled in config, skipping.'; return }
    if (Test-Path -LiteralPath $script:RunKeyPath) {
        $props = Get-ItemProperty -LiteralPath $script:RunKeyPath -Name $script:RunValueName -ErrorAction SilentlyContinue
        if ($null -ne $props) {
            $val = $props.($script:RunValueName)
            if (-not [string]::IsNullOrWhiteSpace($val)) {
                if ([string]::IsNullOrWhiteSpace($State.OriginalRunValue)) { $State.OriginalRunValue = $val }
                if ($PSCmdlet.ShouldProcess("$($script:RunKeyPath)\$($script:RunValueName)", 'Remove WGC autostart registry entry')) {
                    Remove-ItemProperty -LiteralPath $script:RunKeyPath -Name $script:RunValueName
                    Write-Log 'Removed WGC autostart entry from HKCU Run.'
                }
            }
        } else { Write-Log 'WGC autostart entry is already absent from HKCU Run.' }
    }
    $prefsPath = Join-Path $Config['WgcDir'] 'preferences.xml'
    if (-not (Test-Path -LiteralPath $prefsPath)) { Write-Log "WGC preferences.xml not found: $prefsPath" 'WARN'; return }
    if (-not (Stop-WgcProcessesIfRequested -AllowStop:$ForceStop -WhatIf:$WhatIfPreference)) {
        Write-Log 'Skipping WGC preferences.xml modification while WGC is running.' 'WARN'
        return
    }
    if (-not (Test-Path -LiteralPath $script:WgcPrefsBackupFile) -and $PSCmdlet.ShouldProcess($script:WgcPrefsBackupFile, 'Backup WGC preferences.xml')) {
        Ensure-Directory -Path $script:BackupsDir
        Copy-Item -LiteralPath $prefsPath -Destination $script:WgcPrefsBackupFile -Force
        $State.WgcPrefsBackupPath = $script:WgcPrefsBackupFile
        Write-Log "Backed up WGC preferences.xml to $($script:WgcPrefsBackupFile)"
    }
    $updates = @(
        @{ Path = '/protocol/application/user_interface/exit_on_close'; Value = 'true' },
        @{ Path = '/protocol/application/games_manager/background_installation'; Value = 'false' },
        @{ Path = '/protocol/application/games_manager/games/game/auto_update'; Value = 'false' },
        @{ Path = '/protocol/application/upcoming_updates/enabled'; Value = 'false' },
        @{ Path = '/protocol/application/user_interface/autoplay_video_previews'; Value = 'false' },
        @{ Path = '/protocol/application/user_interface/show_survey_on_installation_cancel'; Value = 'false' }
    )
    if ($PSCmdlet.ShouldProcess($prefsPath, 'Disable WGC background, auto_update, upcoming_updates, autoplay, and survey options')) {
        [xml]$doc = Get-Content -LiteralPath $prefsPath -Raw -Encoding UTF8
        $changed = 0
        foreach ($u in $updates) {
            $node = $doc.SelectSingleNode($u.Path)
            if ($null -ne $node) { $node.InnerText = $u.Value; $changed++ }
            else { Write-Log "XML node not found (skipped): $($u.Path)" 'WARN' }
        }
        $settings = New-Object System.Xml.XmlWriterSettings
        $settings.Indent = $true; $settings.IndentChars = '    '; $settings.Encoding = $script:Utf8NoBom
        $writer = [System.Xml.XmlWriter]::Create($prefsPath, $settings)
        try { $doc.Save($writer) } finally { $writer.Dispose() }
        Write-Log "Updated $changed setting(s) in WGC preferences.xml."
    }
}

function Restore-WgcHardening {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config, [Parameter(Mandatory = $true)]$State, [switch]$ForceStop)
    if (-not [string]::IsNullOrWhiteSpace($State.OriginalRunValue)) {
        if ($PSCmdlet.ShouldProcess("$($script:RunKeyPath)\$($script:RunValueName)", 'Restore WGC autostart registry entry')) {
            Set-ItemProperty -LiteralPath $script:RunKeyPath -Name $script:RunValueName -Value $State.OriginalRunValue
            $State.OriginalRunValue = $null
            Write-Log 'Restored WGC autostart entry in HKCU Run.'
        }
    }
    # Prefer stored path, but fall back to the local backups folder if the tool folder was moved
    $backupPath = $script:WgcPrefsBackupFile
    if (-not [string]::IsNullOrWhiteSpace($State.WgcPrefsBackupPath) -and (Test-Path -LiteralPath $State.WgcPrefsBackupPath)) { $backupPath = $State.WgcPrefsBackupPath }
    $prefsPath = Join-Path $Config['WgcDir'] 'preferences.xml'
    if (Test-Path -LiteralPath $backupPath) {
        if (-not (Stop-WgcProcessesIfRequested -AllowStop:$ForceStop -WhatIf:$WhatIfPreference)) {
            Write-Log 'Skipping restore of WGC preferences.xml while WGC is running.' 'WARN'
            return
        }
        if ($PSCmdlet.ShouldProcess($prefsPath, "Restore WGC preferences.xml from $backupPath")) {
            Copy-Item -LiteralPath $backupPath -Destination $prefsPath -Force
            Write-Log 'Restored WGC preferences.xml from backup.'
        }
    }
}

function Get-TargetReportDirectories {
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    return @((Join-Path $Config['WotDir'] 'win64\Reports'), (Join-Path $Config['WotDir'] 'win64\Logs'), (Join-Path $Config['WgcDir'] 'cat\Reports'))
}

function Set-NtfsFolderBlock {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config, [switch]$Skip)
    if ($Skip -or -not $Config['EnableNtfsFolderBlock']) { Write-Log 'NTFS folder block disabled or skipped.'; return }
    foreach ($dir in (Get-TargetReportDirectories -Config $Config)) {
        if ($PSCmdlet.ShouldProcess($dir, 'Clean contents and apply NTFS Deny Write (WD,AD) for Everyone')) {
            Ensure-Directory -Path $dir
            & attrib.exe -r $dir | Out-Null
            if ($Config['CleanLogsAndDohCache']) {
                foreach ($item in @(Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue)) {
                    $itemPath = $item.FullName
                    try { Remove-Item -LiteralPath $itemPath -Recurse -Force -ErrorAction Stop }
                    catch { Write-Log "Skipped locked item (in use by running game): $itemPath" 'WARN' }
                }
            }
            # Remove previous deny ACE first so repeated installs do not stack duplicate entries
            & icacls.exe $dir /remove:d '*S-1-1-0' | Out-Null
            & icacls.exe $dir /deny '*S-1-1-0:(OI)(CI)(WD,AD)' | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "icacls failed for '$dir' with exit code $LASTEXITCODE" }
            Write-Log "Applied NTFS write block on: $dir"
        }
    }
}

function Remove-NtfsFolderBlock {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    foreach ($dir in (Get-TargetReportDirectories -Config $Config)) {
        if (-not (Test-Path -LiteralPath $dir)) { continue }
        if ($PSCmdlet.ShouldProcess($dir, 'Remove NTFS Deny ACE for Everyone and clear read-only attribute')) {
            & icacls.exe $dir /remove:d '*S-1-1-0' | Out-Null
            if ($LASTEXITCODE -ne 0) { Write-Log "icacls /remove:d returned $LASTEXITCODE for: $dir" 'WARN' }
            & attrib.exe -r $dir | Out-Null
            Write-Log "Removed NTFS write block from: $dir"
        }
    }
}

function Clear-CefDohCache {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([Parameter(Mandatory = $true)][hashtable]$Config)
    if (-not $Config['CleanLogsAndDohCache']) { return }
    $targets = @()
    if (-not [string]::IsNullOrWhiteSpace($env:APPDATA)) {
        $targets += (Join-Path $env:APPDATA 'Wargaming.net\WorldOfTanks\profile\cef_cache\Network\Network Persistent State')
    } else {
        Write-Log 'APPDATA is empty; skipping WoT profile CEF cache cleanup.' 'WARN'
    }
    $targets += @(
        (Join-Path $Config['WgcDir'] 'cache\cef\Network Persistent State'),
        (Join-Path $Config['WgcDir'] 'cache\cef\Network\Network Persistent State')
    )
    foreach ($file in $targets) {
        if (-not (Test-Path -LiteralPath $file)) { continue }
        if ($PSCmdlet.ShouldProcess($file, 'Delete cached CEF Network Persistent State (DoH history)')) {
            try { Remove-Item -LiteralPath $file -Force -ErrorAction Stop; Write-Log "Cleared CEF network state: $file" }
            catch { Write-Log "Could not delete locked CEF file '$file': $($_.Exception.Message)" 'WARN' }
        }
    }
}

Export-ModuleMember -Function @(
    'Initialize-AntiSpyRuntime', 'Set-AntiSpyDryRun', 'Get-AntiSpyPaths', 'Write-Log',
    'Test-IsAdministrator', 'Import-AntiSpyConfig', 'Get-StateBackup', 'Save-StateBackup',
    'Get-FilteredHostsLines', 'Set-HostsTelemetryBlock', 'Remove-HostsTelemetryBlock',
    'Get-InboundRulesForApps', 'Set-FirewallProtection', 'Remove-FirewallProtection',
    'Get-RunningWgcProcesses', 'Stop-WgcProcessesIfRequested', 'Set-WgcHardening',
    'Restore-WgcHardening', 'Get-TargetReportDirectories', 'Set-NtfsFolderBlock',
    'Remove-NtfsFolderBlock', 'Clear-CefDohCache'
)
