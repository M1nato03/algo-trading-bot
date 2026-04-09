import subprocess
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

# Get absolute paths
python_path = sys.executable
script_path = os.path.abspath("paper_trader.py")
project_dir = os.path.abspath(".")

# Create the scheduled task
# Runs on the 5th of every month at 10:00 AM
task_name = "AlgoTrader_Monthly_Rebalance"

cmd = [
    'schtasks', '/create',
    '/tn', task_name,
    '/tr', f'"{python_path}" "{script_path}"',
    '/sc', 'monthly',
    '/d', '5',
    '/st', '10:00',
    '/sd', '01/04/2026',
    '/f',  # force overwrite if exists
    '/rl', 'HIGHEST'
]

result = subprocess.run(cmd, capture_output=True, text=True)

if result.returncode == 0:
    print(f"✅ Scheduled task created successfully!")
    print(f"   Task name: {task_name}")
    print(f"   Runs: 5th of every month at 10:00 AM")
    print(f"   Script: {script_path}")
    print(f"   Python: {python_path}")
else:
    print(f"❌ Failed to create task")
    print(f"   Error: {result.stderr}")

# Verify it was created
verify = subprocess.run(
    ['schtasks', '/query', '/tn', task_name, '/fo', 'LIST'],
    capture_output=True, text=True
)
print(f"\nTask details:\n{verify.stdout}")
