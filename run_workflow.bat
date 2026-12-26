@echo off
cd /d %~dp0
echo ============================================
echo Q3 Shadow DOM Accessibility - full workflow
echo ============================================
echo.
echo [1/3] Installing dependencies...
pip install -r requirements.txt >nul 2>&1
if %errorlevel% neq 0 (
    echo WARNING: pip install returned non-zero, dependencies may already be present.
)
echo.
echo [2/3] Starting local testbed server...
start "Q3 Testbed Server" /B python -m http.server 8765 -b 127.0.0.1
timeout /t 4 >nul
echo.
echo [3/3] Running automated test suite...
pytest tests -v --tb=short > reports\console_output.txt 2>&1
if %errorlevel% neq 0 (
    echo.
    echo TESTS FAILED. See reports\console_output.txt
    exit /b %errorlevel%
)
type reports\console_output.txt
echo.
echo WORKFLOW COMPLETE. Testbed: http://127.0.0.1:8765/testbed/index.html
