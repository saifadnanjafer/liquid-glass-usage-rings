# Liquid Glass Usage Rings — one-line installer (Windows)
$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:LOCALAPPDATA 'liquid-glass-usage-rings'
$zip = Join-Path $env:TEMP 'lgur.zip'
Write-Host 'Downloading Liquid Glass Usage Rings...'
Invoke-WebRequest 'https://github.com/saifadnanjafer/liquid-glass-usage-rings/archive/refs/heads/main.zip' -OutFile $zip -UseBasicParsing
$tmp = Join-Path $env:TEMP 'lgur_x'; if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive $zip $tmp -Force
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $tmp 'liquid-glass-usage-rings-main\*') $dest -Recurse -Force
$py = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $py) { Write-Host 'Python not found. Installing Python 3.12 with winget...'; winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements; $env:Path = [Environment]::GetEnvironmentVariable('Path','User') + ';' + [Environment]::GetEnvironmentVariable('Path','Machine') }
python -m pip install --user --quiet -r (Join-Path $dest 'requirements.txt')
Get-CimInstance Win32_Process -Filter "name='pythonw.exe'" | Where-Object { $_.CommandLine -match 'rings.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
$startup = [Environment]::GetFolderPath('Startup')
Copy-Item (Join-Path $dest 'start.vbs') (Join-Path $startup 'LiquidGlassUsageRings.vbs') -Force
# Start-menu shortcut 'Usage Rings Settings' (also: right-click the rings, click the tray icon, or Ctrl+Alt+U)
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Usage Rings Settings.lnk'))
$lnk.TargetPath = 'wscript.exe'; $lnk.Arguments = '"' + (Join-Path $dest 'settings.vbs') + '"'; $lnk.WorkingDirectory = $dest
$lnk.Description = 'Open the Usage Rings settings'; $lnk.Save()
Start-Process wscript.exe -ArgumentList ('"' + (Join-Path $dest 'start.vbs') + '"')
Write-Host 'Done. Hover the drops at the top-centre of your screen; drag to move. Settings: right-click, the tray icon, Ctrl+Alt+U, or Start > Usage Rings Settings.' -ForegroundColor Green
