@echo off
rem Funk UI installer for Windows: double-click it. It downloads the skin, finds your game folder (or lets you
rem select it), installs to ui\custom and places the windows. Run it again any time to update.
setlocal
title Funk UI installer
set "FUNK_FROM=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; $t=Join-Path $env:TEMP ('funk-ui-'+[Guid]::NewGuid().ToString('N')); $c=1; try { New-Item -ItemType Directory -Path $t | Out-Null; [Net.ServicePointManager]::SecurityProtocol=[Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12; Write-Host 'Downloading Funk UI...'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip' -OutFile ($t+'\funk.zip'); Expand-Archive -LiteralPath ($t+'\funk.zip') -DestinationPath $t; $s=$t+'\funk-ui-release'; & powershell.exe -NoProfile -ExecutionPolicy Bypass -File ($s+'\install.ps1') -Source $s; $c=$LASTEXITCODE } catch { Write-Host ('The install did not finish: '+$_.Exception.Message) } finally { Remove-Item -LiteralPath $t -Recurse -Force -ErrorAction SilentlyContinue }; exit $c" & echo. & pause & exit /b
