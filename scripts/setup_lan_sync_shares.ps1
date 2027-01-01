<#
.SYNOPSIS
    Universal LAN discovery, firewall (LocalSubnet) and SMB shares setup for Victus and MateBook.
    Works across any router regardless of Wi-Fi profile (Public/Private) or VPN state.
#>

$ErrorActionPreference = "Stop"

# Ensure Administrator privileges
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "[ERROR] Run this script as Administrator." -ForegroundColor Red
    exit 1
}

$pcName = $env:COMPUTERNAME.ToUpper()
Write-Host "=== Setting up LAN & SMB Shares on $pcName ($env:USERNAME) ===" -ForegroundColor Cyan

# 1. Switch physical Wi-Fi / Ethernet profiles to Private (skip VPN/virtual adapters)
Write-Host "`n[1/4] Updating active LAN/Wi-Fi network profiles to Private..." -ForegroundColor Yellow
$profiles = Get-NetConnectionProfile | Where-Object {
    $_.InterfaceAlias -notmatch "happ|xray|wireguard|wintun|vethernet|bluetooth|loopback|vgate"
}
foreach ($p in $profiles) {
    if ($p.NetworkCategory -ne "Private") {
        try {
            Set-NetConnectionProfile -InterfaceIndex $p.InterfaceIndex -NetworkCategory Private
            Write-Host "  [OK] $($p.Name) ($($p.InterfaceAlias)) -> Private" -ForegroundColor Green
        } catch {
            Write-Host "  [WARN] Could not change $($p.Name): $_" -ForegroundColor DarkYellow
        }
    } else {
        Write-Host "  [OK] $($p.Name) ($($p.InterfaceAlias)) is already Private" -ForegroundColor Green
    }
}

# 2. Ensure discovery & SMB services are running and Automatic
Write-Host "`n[2/4] Ensuring discovery and SMB services are running..." -ForegroundColor Yellow
$services = @("FDResPub", "fdPHost", "SSDPSRV", "LanmanServer", "LanmanWorkstation")
foreach ($svc in $services) {
    $s = Get-Service -Name $svc -ErrorAction SilentlyContinue
    if ($s) {
        if ($s.StartType -ne "Automatic") {
            Set-Service -Name $svc -StartupType Automatic
        }
        if ($s.Status -ne "Running") {
            Start-Service -Name $svc
        }
        Write-Host "  [OK] $svc -> Running (Automatic)" -ForegroundColor Green
    }
}

# 3. Create universal LocalSubnet firewall rules (works on ANY router even if Windows sets Public)
Write-Host "`n[3/4] Configuring universal LocalSubnet firewall rules..." -ForegroundColor Yellow
$fwRules = @(
    @{ Name = "Codex-LAN-SMB-In";   Protocol = "TCP";    Port = 445;  Desc = "Allow SMB from LocalSubnet on any router" },
    @{ Name = "Codex-LAN-SSH-In";   Protocol = "TCP";    Port = 22;   Desc = "Allow OpenSSH from LocalSubnet on any router" },
    @{ Name = "Codex-LAN-mDNS-In";  Protocol = "UDP";    Port = 5353; Desc = "Allow mDNS discovery from LocalSubnet" },
    @{ Name = "Codex-LAN-ICMP-In";  Protocol = "ICMPv4"; Port = $null; Desc = "Allow Ping from LocalSubnet" }
)

foreach ($r in $fwRules) {
    $existing = Get-NetFirewallRule -Name $r.Name -ErrorAction SilentlyContinue
    if ($existing) {
        Remove-NetFirewallRule -Name $r.Name
    }
    $params = @{
        Name          = $r.Name
        DisplayName   = $r.Name
        Description   = $r.Desc
        Direction     = "Inbound"
        Action        = "Allow"
        Enabled       = "True"
        Profile       = "Any"
        RemoteAddress = "LocalSubnet"
        Protocol      = $r.Protocol
    }
    if ($r.Port) {
        $params["LocalPort"] = $r.Port
    }
    New-NetFirewallRule @params | Out-Null
    Write-Host "  [OK] Firewall rule $($r.Name) (LocalSubnet)" -ForegroundColor Green
}

# 4. Create SMB Shares
Write-Host "`n[4/4] Configuring SMB shares..." -ForegroundColor Yellow
$everyoneName = (New-Object System.Security.Principal.SecurityIdentifier("S-1-1-0")).Translate([System.Security.Principal.NTAccount]).Value
Write-Host "  Resolved Everyone account as: $everyoneName" -ForegroundColor Gray
$desktopPath = [Environment]::GetFolderPath("Desktop")
$codexPath = "C:\Codex"
$geminiConfigPath = Join-Path $env:USERPROFILE ".gemini\config"

# Auto-detect Documents folder on D:\
$docsShareName = if ($pcName -like "*VICTUS*") { "Documents_Victus" } else { "Documents_MateBook" }
$docsPath = $null
if ($pcName -like "*VICTUS*" -and (Test-Path "D:\Документы Victus")) {
    $docsPath = "D:\Документы Victus"
} else {
    $candidates = Get-ChildItem "D:\" -Directory -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -like "*Документы*" -or $_.Name -like "*E-Sync*" -or $_.Name -like "*Sync*"
    }
    if ($candidates) {
        $docsPath = ($candidates | Select-Object -First 1).FullName
    }
}

$shares = @(
    @{ Name = "Desktop";      Path = $desktopPath },
    @{ Name = "Codex";        Path = $codexPath },
    @{ Name = "GeminiConfig"; Path = $geminiConfigPath }
)
if ($docsPath) {
    $shares += @{ Name = $docsShareName; Path = $docsPath }
} else {
    Write-Host "  [WARN] Documents folder on D:\ not found automatically!" -ForegroundColor Red
}

foreach ($sh in $shares) {
    if (-not (Test-Path $sh.Path)) {
        Write-Host "  [SKIP] Path not found: $($sh.Path)" -ForegroundColor DarkYellow
        continue
    }
    $existingShare = Get-SmbShare -Name $sh.Name -ErrorAction SilentlyContinue
    if ($existingShare) {
        if ($existingShare.Path -ne $sh.Path) {
            Remove-SmbShare -Name $sh.Name -Force
            New-SmbShare -Name $sh.Name -Path $sh.Path -FullAccess $everyoneName | Out-Null
            Write-Host "  [UPDATED] \\$pcName\$($sh.Name) -> $($sh.Path)" -ForegroundColor Green
        } else {
            Grant-SmbShareAccess -Name $sh.Name -AccountName $everyoneName -AccessRight Full -Force | Out-Null
            Write-Host "  [OK] \\$pcName\$($sh.Name) -> $($sh.Path)" -ForegroundColor Green
        }
    } else {
        New-SmbShare -Name $sh.Name -Path $sh.Path -FullAccess $everyoneName | Out-Null
        Write-Host "  [CREATED] \\$pcName\$($sh.Name) -> $($sh.Path)" -ForegroundColor Green
    }
}

Write-Host "`n=== Done! Current SMB Shares on $pcName ===" -ForegroundColor Cyan
Get-SmbShare | Where-Object { $_.Name -notmatch '\$$' } | Select-Object Name, Path | Format-Table -AutoSize
