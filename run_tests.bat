@echo off
cd /d %~dp0
echo Running Q3 test suite...
pytest tests -v --tb=short
if %errorlevel% neq 0 (
    echo TESTS FAILED.
    exit /b %errorlevel%
)
echo TESTS PASSED.
