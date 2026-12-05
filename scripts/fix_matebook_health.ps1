$ErrorActionPreference = 'SilentlyContinue'
if (-not (Test-Path 'C:\Codex\scratch')) {
    New-Item -ItemType Directory -Path 'C:\Codex\scratch' | Out-Null
}
$log = 'C:\Codex\scratch\matebook_fix_log.txt'
"=== MATEBOOK SYSTEM FIX LOG ($(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')) ===" | Out-File $log -Encoding utf8

Write-Host "1. Stopping and disabling crashing HW_OSDServer..." -ForegroundColor Cyan
Stop-Service -Name 'HW_OSDServer' -Force
Set-Service -Name 'HW_OSDServer' -StartupType Disabled
"HW_OSDServer: Stopped & Disabled" | Out-File $log -Append -Encoding utf8

Write-Host "2. Switching HappService to Manual (prevents Wintun conflict with WireGuard)..." -ForegroundColor Cyan
Stop-Service -Name 'HappService' -Force
Set-Service -Name 'HappService' -StartupType Manual
"HappService: Stopped & Set to Manual" | Out-File $log -Append -Encoding utf8

Write-Host "3. Disabling redundant VPN adapters (OpenVPN / TAP / vgate0)..." -ForegroundColor Cyan
$vpnAdapters = Get-NetAdapter -IncludeHidden | Where-Object {
    $_.InterfaceDescription -match 'TAP-Windows|OpenVPN|Rust Wintun' -or $_.Name -match 'vgate0|OpenVPN'
}
foreach ($ad in $vpnAdapters) {
    Disable-NetAdapter -Name $ad.Name -Confirm:$false
    "Disabled adapter: $($ad.Name) ($($ad.InterfaceDescription))" | Out-File $log -Append -Encoding utf8
}

Write-Host "4. Fixing Intel Wi-Fi 6E AX211 (Disable MIMO SMPS power saving to stop Event 5010)..." -ForegroundColor Cyan
Set-NetAdapterAdvancedProperty -Name 'Беспроводная сеть' -RegistryKeyword 'MIMOPowerSaveMode' -RegistryValue 3
Set-NetAdapterPowerManagement -Name 'Беспроводная сеть' -SelectiveSuspend Disabled
Get-NetIPInterface -AddressFamily IPv4 | Where-Object { $_.Forwarding -eq 'Enabled' } | ForEach-Object {
    Set-NetIPInterface -InterfaceIndex $_.InterfaceIndex -AddressFamily IPv4 -Forwarding Disabled
}
"Wi-Fi AX211: MIMOPowerSaveMode=3 (No SMPS), Forwarding=Disabled" | Out-File $log -Append -Encoding utf8

Write-Host "5. Disabling Fast Startup (fixes explorer.exe memory written crash on shutdown)..." -ForegroundColor Cyan
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name 'HiberbootEnabled' -Value 0 -Type DWord
"Fast Startup (HiberbootEnabled): Disabled (0)" | Out-File $log -Append -Encoding utf8

Write-Host "6. Cleaning Windows system temp cache..." -ForegroundColor Cyan
Remove-Item -Path 'C:\Windows\Temp\*' -Recurse -Force
"C:\Windows\Temp cleaned" | Out-File $log -Append -Encoding utf8

Write-Host "`nDONE! Log saved to $log" -ForegroundColor Green
Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
