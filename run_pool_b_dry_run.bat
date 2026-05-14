@echo off
setlocal

:: =========================================================================
:: Pool B Dry Run Preview - Windows Batch Script
:: =========================================================================

set PROJECT_DIR=E:\Python\python_youtube\project
set LOG_FILE=%PROJECT_DIR%\logs\pool_b_dry_run.log

:: 1. Navigate to project directory
cd /d %PROJECT_DIR%

:: 2. Ensure logs folder exists
if not exist logs mkdir logs

:: 3. Set Safety Environment Variables
set TRADING_MODE=paper
set LIVE_TRADING_ENABLED=false
set POOL_B_DRY_RUN=true
set POOL_B_EXIT_MODE=baseline

echo --------------------------------------------------------- >> %LOG_FILE%
echo [%DATE% %TIME%] Starting Pool B Dry Run >> %LOG_FILE%
echo --------------------------------------------------------- >> %LOG_FILE%

:: 4. Run Pool B Scanner
python pool_b_scanner.py >> %LOG_FILE% 2>&1

:: 5. Handle Exit Code
set EXIT_CODE=%ERRORLEVEL%
if %EXIT_CODE% EQU 0 (
    echo [%DATE% %TIME%] SUCCESS: Pool B Dry Run completed. >> %LOG_FILE%
) else (
    echo [%DATE% %TIME%] FAILED: Pool B Dry Run exited with code %EXIT_CODE%. >> %LOG_FILE%
)

echo. >> %LOG_FILE%

exit /b %EXIT_CODE%
