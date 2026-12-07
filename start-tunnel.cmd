@echo off
cd /d "%~dp0"
rem 와이파이가 달라도 접속되는 모드 (같은 와이파이면 start-all.cmd 를 쓰세요)
start "1 API (8000)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" api
start "2 Worker" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" worker
start "3 Emotion (8001)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-local-development.ps1" emotion
timeout /t 5 /nobreak >nul
start "4 Tunnel + Mobile" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\run-tunnel.ps1"
