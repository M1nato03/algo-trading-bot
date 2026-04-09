import sys

win_pnls = []
loss_pnls = []

try:
    with open('clean_rebuild/phase3_validation_results.txt', 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    start_idx = 0
    for i, line in enumerate(lines):
        if 'TRADE LOG' in line:
            start_idx = i + 3
            break

    for line in lines[start_idx:]:
        if '---' in line or '===' in line or 'HOLDOUT' in line or not line.strip():
            continue
        parts = [p.strip() for p in line.split('|')]
        if len(parts) >= 6:
            try:
                pnl = float(parts[5])
                if pnl > 0:
                    win_pnls.append(pnl)
                else:
                    loss_pnls.append(pnl)
            except ValueError:
                pass

    if not win_pnls and not loss_pnls:
        print("No trades found.")
        sys.exit(0)

    avg_win = sum(win_pnls) / len(win_pnls) if win_pnls else 0
    avg_loss = sum(loss_pnls) / len(loss_pnls) if loss_pnls else 0
    
    total_trades = len(win_pnls) + len(loss_pnls)
    win_rate = len(win_pnls) / total_trades
    loss_rate = len(loss_pnls) / total_trades
    
    ev = (win_rate * avg_win) + (loss_rate * avg_loss)

    print(f'1. Average P&L % on winning trades: {avg_win:.2f}%')
    print(f'2. Average P&L % on losing trades: {avg_loss:.2f}%')
    print(f'3. Expected Value: ({win_rate:.4f} * {avg_win:.2f}) + ({loss_rate:.4f} * {avg_loss:.2f}) = {ev:.2f}%')
    print(f'4. Is expected value positive or negative? {"POSITIVE" if ev > 0 else "NEGATIVE"}')

except Exception as e:
    print("Error:", e)
