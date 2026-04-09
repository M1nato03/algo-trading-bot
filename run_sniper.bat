@echo off
:: Step 1: Navigate to your trading folder
cd /d "E:\Python\python_youtube\project"

:: Step 2: Log the date and time of the run
echo. >> daily_run_log.txt
echo ========================================= >> daily_run_log.txt
echo RUNNING QUANT SNIPER PIPELINE >> daily_run_log.txt
date /t >> daily_run_log.txt
time /t >> daily_run_log.txt

:: Step 3: Run Pool B (Dip Buyer)
echo Running Dip Buyer v4... >> daily_run_log.txt
python bear_dip_buyer_v4.py >> daily_run_log.txt 2>&1

:: Step 4: Run Pool A (Momentum Engine)
echo Running Paper Trader... >> daily_run_log.txt
python paper_trader.py >> daily_run_log.txt 2>&1

echo Execution Complete! >> daily_run_log.txt