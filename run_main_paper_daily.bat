@echo off
setlocal

:: =========================================================================
:: Main Paper Daily Workflow - Windows Batch Script
:: =========================================================================
:: This script runs the central paper-trading daily pipeline.
:: TODO: Test manually before scheduling. 
:: WARNING: This script mutates paper-mode state files.
:: =========================================================================

set PROJECT_DIR=E:\Python\python_youtube\project
set LOG_FILE=%PROJECT_DIR%\logs\main_paper_daily.log

:: 1. Navigate to project directory
cd /d %PROJECT_DIR%

:: 2. Ensure logs folder exists
if not exist logs mkdir logs

:: 3. Set Safety Environment Variables
set TRADING_MODE=paper
set LIVE_TRADING_ENABLED=false
set POOL_B_DRY_RUN=false

echo --------------------------------------------------------- >> %LOG_FILE%
echo [%DATE% %TIME%] Starting Main Paper Daily Workflow >> %LOG_FILE%
echo --------------------------------------------------------- >> %LOG_FILE%

:: 4. Step 1: Health Check
echo [%DATE% %TIME%] Running Step 1: Health Check >> %LOG_FILE%
python health_check.py >> %LOG_FILE% 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [%DATE% %TIME%] FAILED: Health check failed. Aborting pipeline. >> %LOG_FILE%
    exit /b %ERRORLEVEL%
)

:: 5. Step 2: Pool A Legacy Paper Trader
echo [%DATE% %TIME%] Running Step 2: Paper Trader >> %LOG_FILE%
python paper_trader.py >> %LOG_FILE% 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [%DATE% %TIME%] FAILED: Paper trader failed. Continuing with caution... >> %LOG_FILE%
)

:: 6. Step 3: Pool B Dip Buyer Scanner
echo [%DATE% %TIME%] Running Step 3: Pool B Scanner >> %LOG_FILE%
python pool_b_scanner.py >> %LOG_FILE% 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [%DATE% %TIME%] FAILED: Pool B scanner failed. Continuing with caution... >> %LOG_FILE%
)

:: 7. Step 4: Pool A Daily Trade Sheet (Archive API)
echo [%DATE% %TIME%] Running Step 4: Pool A Trade Sheet API >> %LOG_FILE%
python -c "from archive.pool_a_daily_scanner_api import run_daily_scanner; run_daily_scanner()" >> %LOG_FILE% 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [%DATE% %TIME%] FAILED: Pool A scanner API failed. >> %LOG_FILE%
)

echo --------------------------------------------------------- >> %LOG_FILE%
echo [%DATE% %TIME%] Main Paper Daily Workflow Completed. >> %LOG_FILE%
echo --------------------------------------------------------- >> %LOG_FILE%
echo. >> %LOG_FILE%

exit /b 0
