@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0layout.ps1" & echo. & pause & exit /b
