# Removes LinForm from Windows. Your saved profiles are KEPT unless you pass -Purge.
#   powershell -ExecutionPolicy Bypass -File .\uninstall.ps1 [-Purge] [-Yes]
param([switch]$Purge, [switch]$Yes)
$ErrorActionPreference = 'Continue'
Set-Location $env:TEMP
$App  = Join-Path $env:LOCALAPPDATA 'Programs\LinForm'
$Conf = Join-Path $env:APPDATA 'linform'
$Data = Join-Path $env:LOCALAPPDATA 'linform'

if ($Purge -and -not $Yes) {
  Write-Host "-Purge will PERMANENTLY delete:"; Write-Host "   $Conf   (your local profiles / vault / settings)"; Write-Host "   $Data   (built-in browser data)"
  if ((Read-Host "Type DELETE to continue") -ne 'DELETE') { Write-Host "Cancelled. Nothing was removed."; exit 1 }
}
$syncNote = $null
try { $s = Get-Content (Join-Path $Conf 'settings.json') -Raw -ErrorAction Stop | ConvertFrom-Json; if ($s.vault_path) { $syncNote = $s.vault_path } } catch {}

Write-Host "- Stopping LinForm if it is running"
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*$App*linform.py*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 400

Write-Host "- Removing app, shortcut and browser helper registrations"
foreach ($dir in 'Programs','Desktop') { Remove-Item (Join-Path ([Environment]::GetFolderPath($dir)) 'LinForm.lnk') -Force -ErrorAction SilentlyContinue }
Remove-Item 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\LinForm' -Recurse -Force -ErrorAction SilentlyContinue
foreach ($k in 'HKCU:\Software\Google\Chrome','HKCU:\Software\Chromium','HKCU:\Software\Microsoft\Edge','HKCU:\Software\BraveSoftware\Brave-Browser','HKCU:\Software\Mozilla') {
  Remove-Item "$k\NativeMessagingHosts\com.linform.host" -Force -ErrorAction SilentlyContinue
}
Remove-Item $App -Recurse -Force -ErrorAction SilentlyContinue
Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'LinForm' -ErrorAction SilentlyContinue      # start-at-sign-in entry
Remove-Item (Join-Path $Conf 'approved.json') -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Conf 'remember.bin') -Force -ErrorAction SilentlyContinue      # remembered master-password key

if ($Purge) { Write-Host "- Deleting profiles and app data (-Purge)"; Remove-Item $Conf, $Data -Recurse -Force -ErrorAction SilentlyContinue }
else        { Write-Host "- Your profiles were kept in $Conf  (use -Purge to delete them)" }
if ($syncNote) { Write-Host "- Note: your SYNCED vault file was not touched: $syncNote  (delete it yourself if you want it gone from all devices)" }

Write-Host ""; Write-Host "LinForm was removed from this computer."
Write-Host "One manual step is left: remove the browser extension (chrome://extensions or about:addons -> LinForm -> Remove)."

if ($Host.Name -eq 'ConsoleHost') { Read-Host 'Press Enter to close' | Out-Null }

