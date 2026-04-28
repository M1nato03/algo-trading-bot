"""
setup_scheduler.py — Windows Task Scheduler Setup for Quant Sniper
═══════════════════════════════════════════════════════════════════
Creates scheduled tasks for:
  1. Sentiment Engine  — Daily Mon-Fri at 3:00 PM IST
  2. Paper Trader       — Monthly on the 5th at 10:00 AM IST

Run: python setup_scheduler.py
(Requires admin privileges for schtasks)
"""

import subprocess
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

# Get absolute paths
python_path = sys.executable
project_dir = os.path.dirname(os.path.abspath(__file__))

# ─── Task 1: Sentiment Engine (daily at 3:00 PM Mon-Fri) ────────────────────
sentiment_script = os.path.join(project_dir, "sentiment_engine.py")
sentiment_task = "AlgoTrader_Sentiment_Engine"

cmd_sentiment = [
    'schtasks', '/create',
    '/tn', sentiment_task,
    '/tr', f'"{python_path}" "{sentiment_script}" --run',
    '/sc', 'weekly',
    '/d', 'MON,TUE,WED,THU,FRI',
    '/st', '15:00',
    '/f',  # force overwrite if exists
    '/rl', 'HIGHEST'
]

print(f"📅 Creating Task: {sentiment_task}")
result = subprocess.run(cmd_sentiment, capture_output=True, text=True)

if result.returncode == 0:
    print(f"  ✅ Scheduled: {sentiment_task}")
    print(f"     Runs: Mon-Fri at 3:00 PM IST")
    print(f"     Script: {sentiment_script}")
else:
    print(f"  ❌ Failed: {result.stderr}")

# ─── Task 2: Paper Trader (Quarterly on the 5th at 10:00 AM) ────────────────
trader_script = os.path.join(project_dir, "paper_trader.py")
old_trader_task = "AlgoTrader_Monthly_Rebalance"
trader_task = "AlgoTrader_Quarterly_Rebalance"

# Clean up the old monthly task if it exists
subprocess.run(['schtasks', '/delete', '/tn', old_trader_task, '/f'], capture_output=True)

cmd_trader = [
    'schtasks', '/create',
    '/tn', trader_task,
    '/tr', f'"{python_path}" "{trader_script}"',
    '/sc', 'monthly',
    '/m', 'JAN,APR,JUL,OCT', # specific months
    '/d', '5',
    '/st', '10:00',
    '/sd', '01/04/2026',
    '/f',  # force overwrite if exists
    '/rl', 'HIGHEST'
]

print(f"\n📅 Creating Task: {trader_task}")
result = subprocess.run(cmd_trader, capture_output=True, text=True)

if result.returncode == 0:
    print(f"  ✅ Scheduled: {trader_task}")
    print(f"     Runs: 5th of Jan, Apr, Jul, Oct at 10:00 AM")
    print(f"     Script: {trader_script}")
else:
    print(f"  ❌ Failed: {result.stderr}")

# ─── Task 3: Model Accuracy Tracker (daily at 4:15 PM Mon-Fri) ──────────────
tracker_script = os.path.join(project_dir, "model_accuracy_tracker.py")
tracker_task = "AlgoTrader_Model_Accuracy"

cmd_tracker = [
    'schtasks', '/create',
    '/tn', tracker_task,
    '/tr', f'"{python_path}" "{tracker_script}"',
    '/sc', 'weekly',
    '/d', 'MON,TUE,WED,THU,FRI',
    '/st', '16:15',
    '/f',  # force overwrite if exists
    '/rl', 'HIGHEST'
]

print(f"\n📅 Creating Task: {tracker_task}")
result = subprocess.run(cmd_tracker, capture_output=True, text=True)

if result.returncode == 0:
    print(f"  ✅ Scheduled: {tracker_task}")
    print(f"     Runs: Mon-Fri at 4:15 PM IST (after paper_trader)")
    print(f"     Script: {tracker_script}")
else:
    print(f"  ❌ Failed: {result.stderr}")

# ─── Task 4: Social Sentiment (daily at 3:20 PM Mon-Fri) ────────────────────
social_script = os.path.join(project_dir, "social_sentiment.py")
social_task = "AlgoTrader_Social_Sentiment"

cmd_social = [
    'schtasks', '/create',
    '/tn', social_task,
    '/tr', f'"{python_path}" "{social_script}" --run',
    '/sc', 'weekly',
    '/d', 'MON,TUE,WED,THU,FRI',
    '/st', '15:20',
    '/f',  # force overwrite if exists
    '/rl', 'HIGHEST'
]

print(f"\n📅 Creating Task: {social_task}")
result = subprocess.run(cmd_social, capture_output=True, text=True)

if result.returncode == 0:
    print(f"  ✅ Scheduled: {social_task}")
    print(f"     Runs: Mon-Fri at 3:20 PM IST (before sentiment_engine)")
    print(f"     Script: {social_script}")
else:
    print(f"  ❌ Failed: {result.stderr}")

# ─── Verify all tasks ───────────────────────────────────────────────────────
print(f"\n{'='*60}")
print(f"📋 TASK VERIFICATION")
print(f"{'='*60}")

for task_name in [sentiment_task, trader_task, tracker_task, social_task]:
    verify = subprocess.run(
        ['schtasks', '/query', '/tn', task_name, '/fo', 'LIST'],
        capture_output=True, text=True
    )
    if verify.returncode == 0:
        print(f"\n✅ {task_name}:")
        for line in verify.stdout.strip().split('\n'):
            if any(k in line for k in ['Task Name', 'Next Run', 'Status', 'Schedule']):
                print(f"   {line.strip()}")
    else:
        print(f"\n❌ {task_name}: Not found or error")

