@echo off
cd /d %~dp0
echo Starting local testbed server on http://127.0.0.1:8765 ...
start "Q3 Testbed Server" /B python -m http.server 8765 -b 127.0.0.1
echo Server started (background). Testbed: http://127.0.0.1:8765/testbed/index.html
pause
