# LinForm installer for Windows 10/11 (per-user, no admin needed).
# Run:  powershell -ExecutionPolicy Bypass -File .\install.ps1     (or double-click install.bat)
param([switch]$NoAutostart)          # -NoAutostart: don't start LinForm when you sign in
$ErrorActionPreference = 'Stop'
$here  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ExtId = (Get-Content (Join-Path $here 'ext_id.txt') -Raw).Trim()
$App   = Join-Path $env:LOCALAPPDATA 'Programs\LinForm'

# ---- find Python 3.9+ (installs it with winget if it is missing)
function Find-Python {
  $cands = @(@('py','-3'), @('python'), @('python3'))
  foreach ($d in (Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) { $cands += ,@("$($d.FullName)\python.exe") }
  foreach ($cand in $cands) {
    $exe = $cand[0]; $extra = @(); if ($cand.Count -gt 1) { $extra = $cand[1..($cand.Count-1)] }
    try {
      $ok = & $exe @extra -c "import sys; print(int(sys.version_info >= (3,9)))" 2>$null
      if ($LASTEXITCODE -eq 0 -and $ok -eq '1') { return @{ Exe = $exe; Extra = $extra } }
    } catch {}
  }
  return $null
}
$found = Find-Python
if (-not $found -and (Get-Command winget -ErrorAction SilentlyContinue)) {
  Write-Host "Python was not found - installing Python 3.12 with winget (a few minutes)..."
  & winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
  $found = Find-Python
}
if (-not $found) {
  Write-Host "Python 3.9 or newer was not found and could not be installed automatically." -ForegroundColor Yellow
  Write-Host "Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this setup again."; exit 1
}
$pyExe = $found.Exe; $pyArgs = $found.Extra

if (Test-Path $App) { Write-Host "Existing LinForm install found: updating it (your profiles are kept)." }
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like "*$App*linform.py*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

New-Item -ItemType Directory -Force -Path $App | Out-Null
foreach ($f in 'linform.py','browser_pane.py','fill.js','linform_host.py','requirements.txt','linform.ico','linform.png') { Copy-Item (Join-Path $here "app\$f") $App -Force }
if (Test-Path "$App\extension") { Remove-Item "$App\extension" -Recurse -Force }
Copy-Item (Join-Path $here 'extension') "$App\extension" -Recurse
Copy-Item (Join-Path $here 'uninstall.ps1') $App -Force
Copy-Item (Join-Path $here 'uninstall.bat') $App -Force

Write-Host "Creating Python environment and installing PySide6 (a few minutes the first time)..."
& $pyExe @pyArgs -m venv "$App\venv"
$venvPy = "$App\venv\Scripts\python.exe"
& $venvPy -m pip install -q --upgrade pip
& $venvPy -m pip install -q -r "$App\requirements.txt"
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed." -ForegroundColor Red; exit 1 }

# ---- start LinForm quietly in the tray when you sign in (can be switched off later: LinForm > Settings)
if (-not $NoAutostart) { & $venvPy "$App\linform.py" --autostart on | Out-Null }

# ---- native-messaging helper (lets the browser extension talk to the app)
$bat = "$App\linform_host.bat"
Set-Content -Path $bat -Value ("@echo off`r`n`"$venvPy`" `"$App\linform_host.py`" %*") -Encoding ASCII
$chromeManifest = "$App\native-chrome.json"; $ffManifest = "$App\native-firefox.json"
@{ name='com.linform.host'; description='LinForm native bridge'; path=$bat; type='stdio'
   allowed_origins=@("chrome-extension://$ExtId/") } | ConvertTo-Json | Set-Content $chromeManifest -Encoding ASCII
@{ name='com.linform.host'; description='LinForm native bridge'; path=$bat; type='stdio'
   allowed_extensions=@('linform@local') } | ConvertTo-Json | Set-Content $ffManifest -Encoding ASCII
foreach ($k in 'HKCU:\Software\Google\Chrome','HKCU:\Software\Chromium','HKCU:\Software\Microsoft\Edge','HKCU:\Software\BraveSoftware\Brave-Browser') {
  $key = "$k\NativeMessagingHosts\com.linform.host"
  New-Item -Path $key -Force | Out-Null; Set-ItemProperty -Path $key -Name '(default)' -Value $chromeManifest
}
$key = 'HKCU:\Software\Mozilla\NativeMessagingHosts\com.linform.host'
New-Item -Path $key -Force | Out-Null; Set-ItemProperty -Path $key -Name '(default)' -Value $ffManifest

# ---- Start Menu shortcut
$ws = New-Object -ComObject WScript.Shell
foreach ($dir in 'Programs','Desktop') {                       # Start Menu + Desktop shortcuts, both with the LinForm icon
  $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath($dir)) 'LinForm.lnk'))
  $lnk.TargetPath = "$App\venv\Scripts\pythonw.exe"; $lnk.Arguments = "`"$App\linform.py`""
  $lnk.WorkingDirectory = $App; $lnk.Description = 'LinForm'; $lnk.IconLocation = "$App\linform.ico"; $lnk.Save()
}

# ---- entry in Windows Settings > Apps (so it can be uninstalled from there)
$ver = (Get-Content "$App\extension\manifest.json" -Raw | ConvertFrom-Json).version
$uk = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\LinForm'
New-Item -Path $uk -Force | Out-Null
Set-ItemProperty -Path $uk -Name DisplayName -Value 'LinForm'
Set-ItemProperty -Path $uk -Name DisplayVersion -Value $ver
Set-ItemProperty -Path $uk -Name Publisher -Value 'LinForm'
Set-ItemProperty -Path $uk -Name DisplayIcon -Value "$App\linform.ico"
Set-ItemProperty -Path $uk -Name InstallLocation -Value $App
Set-ItemProperty -Path $uk -Name UninstallString -Value "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$App\uninstall.ps1`""
Set-ItemProperty -Path $uk -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $uk -Name NoRepair -Value 1 -Type DWord

Write-Host ""
Write-Host "Installed. Start LinForm from the Start Menu or the Desktop icon (search 'LinForm')." -ForegroundColor Green
Write-Host "Next: load (or reload) the extension from  $App\extension"
Write-Host "  Chrome/Edge/Brave: chrome://extensions (or edge://extensions) -> Developer mode -> Load unpacked"
Write-Host "  Firefox: about:debugging#/runtime/this-firefox -> Load Temporary Add-on -> manifest.json"
if (-not $NoAutostart) { Write-Host "LinForm will start quietly in the tray when you sign in (LinForm > Settings turns this off)." }
Write-Host "Uninstall later:  $App\uninstall.bat   (add --purge to also delete your profiles)"
