@{
    # Paths to game and launcher directories (adjust to your installation)
    WotDir = 'C:\Games\World_of_Tanks_EU'
    WgcDir = 'C:\Games\Wargaming.net\GameCenter'

    # Feature toggles
    EnableHostsBlock = $true
    EnableFirewallErrorMonitorBlock = $true
    EnableFirewallDohBlock = $true
    DisableInboundP2PRules = $true
    DisableWgcAutostartAndBackground = $true
    EnableNtfsFolderBlock = $true
    CleanLogsAndDohCache = $true

    # Identifiers for idempotent install and clean uninstall
    FirewallRulePrefix = 'WoT_AntiSpy'
    HostsMarkerStart = '# >>> WoT_AntiSpy START'
    HostsMarkerEnd = '# <<< WoT_AntiSpy END'

    # Pure Wargaming telemetry domains only (no global 3rd-party ad blocking in hosts)
    WgTelemetryDomains = @(
        'cat.wargaming.net'
        'wgusst-wgceu.wargaming.net'
        'wgusstipv6-wgceu.wargaming.net'
        'cm-eu.wargaming.net'
        'collect.wargaming.net'
        'cspreport.wargaming.net'
    )

    # DNS-over-HTTPS servers blocked ONLY for WoT/WGC CEF executables in Windows Firewall
    DohRemoteIps = @(
        '8.8.8.8'
        '8.8.4.4'
        '1.1.1.1'
        '1.0.0.1'
        '208.67.222.222'
        '208.67.220.220'
        '2001:4860:4860::8888'
        '2001:4860:4860::8844'
        '2606:4700:4700::1111'
        '2606:4700:4700::1001'
        # chrome.cloudflare-dns.com (Chromium auto-upgrade when system DNS is 1.1.1.1)
        '162.159.61.3'
        '172.64.41.3'
        '2a06:98c1:52::3'
        '2803:f800:53::3'
        # doh.opendns.com
        '146.112.41.2'
        '2620:119:fc::2'
    )
    DohPorts = @('443', '853')

    # Logging limits
    LogRetentionCount = 5
    MaxLogSizeKB = 1024
}
