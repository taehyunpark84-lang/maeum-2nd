@echo off
cd /d "%~dp0"
start "1 API" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" api
start "2 Worker" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" worker
start "3 Emotion" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" emotion
timeout /t 8 /nobreak >nul
start "4 Mobile (Expo)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" mobile
