@echo off
setlocal

:: =========================================================================
:: Health Check Runner - Windows Batch Script
:: =========================================================================

set PROJECT_DIR=E:\Python\python_youtube\project
set LOG_FILE=%PROJECT_DIR%\logs\health_check_runner.log

:: 1. Navigate to project directory
cd /d %PROJECT_DIR%

:: 2. Ensure logs folder exists
if not exist logs mkdir logs

:: 3. Set Safety Environment Variables
set TRADING_MODE=paper
set LIVE_TRADING_ENABLED=false

echo --------------------------------------------------------- >> %LOG_FILE%
echo [%DATE% %TIME%] Starting Health Check Runner >> %LOG_FILE%
echo --------------------------------------------------------- >> %LOG_FILE%

:: 4. Run Health Check
python health_check.py >> %LOG_FILE% 2>&1

:: 5. Handle Exit Code
set EXIT_CODE=%ERRORLEVEL%
if %EXIT_CODE% EQU 0 (
    echo [%DATE% %TIME%] SUCCESS: Health Check completed. >> %LOG_FILE%
) else (
    echo [%DATE% %TIME%] FAILED: Health Check exited with code %EXIT_CODE%. >> %LOG_FILE%
)

echo. >> %LOG_FILE%

exit /b %EXIT_CODE%
