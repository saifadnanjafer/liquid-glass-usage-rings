@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"name='pythonw.exe'\" | Where-Object { $_.CommandLine -match 'rings.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
