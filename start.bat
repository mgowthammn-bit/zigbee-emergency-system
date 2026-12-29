@echo off
title Zigbee Emergency System
echo Starting Zigbee Emergency System on http://127.0.0.1:8000 ...
start "" http://127.0.0.1:8000
python "%~dp0server.py" 8000
pause
