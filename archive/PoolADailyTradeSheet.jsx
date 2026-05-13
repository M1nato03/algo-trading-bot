import React, { useEffect, useState } from "react";

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

const percent = (value) => `${(Number(value || 0) * 100).toFixed(2)}%`;

function TradeTable({ title, rows, columns, emptyText }) {
  return (
    <section className="trade-sheet-section" style={{ marginBottom: "2rem" }}>
      <div className="trade-sheet-section-header" style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid #ccc", paddingBottom: "0.5rem", marginBottom: "1rem" }}>
        <h3 style={{ margin: 0 }}>{title}</h3>
        <span style={{ fontWeight: "bold", background: "#eee", padding: "2px 8px", borderRadius: "12px" }}>{rows.length}</span>
      </div>

      {rows.length === 0 ? (
        <div className="trade-sheet-empty" style={{ padding: "1rem", color: "#666", fontStyle: "italic" }}>
          {emptyText}
        </div>
      ) : (
        <div className="trade-sheet-table-wrap" style={{ overflowX: "auto" }}>
          <table className="trade-sheet-table" style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
            <thead>
              <tr style={{ background: "#f8f9fa", borderBottom: "2px solid #dee2e6" }}>
                {columns.map((column) => (
                  <th key={column.key} style={{ padding: "0.75rem" }}>{column.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <tr key={`${row.ticker || row.Ticker}-${index}`} style={{ borderBottom: "1px solid #eee" }}>
                  {columns.map((column) => (
                    <td key={column.key} style={{ padding: "0.75rem" }}>{column.render(row)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function PoolADailyTradeSheet() {
  const [sheet, setSheet] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function fetchTradeSheet() {
    setLoading(true);
    setError("");

    try {
      // Point this to your actual Flask server URL if it's hosted elsewhere
      const response = await fetch("http://127.0.0.1:5000/api/pool_a/daily_scanner", {
        method: "POST",
      });
      const payload = await response.json();

      if (!response.ok) {
        throw new Error(payload.error || "Daily scanner failed");
      }

      setSheet(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchTradeSheet();
  }, []);

  const openColumns = [
    { key: "ticker", label: "Ticker", render: (row) => row.ticker },
    { key: "shares", label: "Qty", render: (row) => row.shares },
    { key: "entry", label: "Entry", render: (row) => currency.format(row.entry_price) },
    { key: "current", label: "Current", render: (row) => currency.format(row.current_price) },
    { key: "pnl", label: "Unrealized", render: (row) => <span style={{ color: row.unrealized_pnl >= 0 ? "green" : "red" }}>{currency.format(row.unrealized_pnl)}</span> },
    { key: "pnlPct", label: "PnL %", render: (row) => <span style={{ color: row.unrealized_pnl_pct >= 0 ? "green" : "red" }}>{percent(row.unrealized_pnl_pct)}</span> },
    { key: "stop", label: "SL", render: (row) => currency.format(row.stop_loss_price) },
    { key: "tp", label: "TP", render: (row) => currency.format(row.take_profit_price) },
    { key: "days", label: "Days", render: (row) => row.days_held },
  ];

  const exitColumns = [
    { key: "ticker", label: "Ticker", render: (row) => row.ticker },
    { key: "reason", label: "Reason", render: (row) => <span style={{ fontWeight: "bold", color: row.exit_reason === "TAKE_PROFIT" ? "green" : row.exit_reason === "STOP_LOSS" ? "red" : "orange" }}>{row.exit_reason}</span> },
    { key: "shares", label: "Qty", render: (row) => row.shares },
    { key: "exit", label: "Exit Price", render: (row) => currency.format(row.suggested_exit_price) },
    { key: "net", label: "Est. Net PnL", render: (row) => <span style={{ color: row.estimated_net_pnl >= 0 ? "green" : "red" }}>{currency.format(row.estimated_net_pnl)}</span> },
  ];

  const buyColumns = [
    { key: "ticker", label: "Ticker", render: (row) => row.ticker },
    { key: "prob", label: "AI Prob.", render: (row) => <span style={{ fontWeight: "bold", color: "#0056b3" }}>{percent(row.probability)}</span> },
    { key: "alloc", label: "Est. Allocation", render: (row) => currency.format(row.target_allocation) },
    { key: "shares", label: "Target Qty", render: (row) => row.target_shares },
    { key: "entry", label: "Entry (Last Close)", render: (row) => currency.format(row.current_price) },
    { key: "stop", label: "Est. SL", render: (row) => currency.format(row.stop_loss_price) },
    { key: "tp", label: "Est. TP", render: (row) => currency.format(row.take_profit_price) },
  ];

  return (
    <div className="pool-a-dashboard" style={{ padding: "2rem", fontFamily: "sans-serif", maxWidth: "1200px", margin: "0 auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "2rem" }}>
        <h2>Quant Sniper v8 - Daily Execution</h2>
        <button
          onClick={fetchTradeSheet}
          disabled={loading}
          style={{ padding: "10px 20px", background: "#000", color: "#fff", border: "none", borderRadius: "5px", cursor: loading ? "wait" : "pointer" }}
        >
          {loading ? "Scanning Markets..." : "Run Daily Scanner"}
        </button>
      </div>

      {error && (
        <div style={{ background: "#ffe6e6", borderLeft: "4px solid red", padding: "1rem", color: "red", marginBottom: "2rem" }}>
          <strong>Error: </strong> {error}
        </div>
      )}

      {sheet && !loading && (
        <>
          <div style={{ background: "#f8f9fa", padding: "1rem", borderRadius: "8px", marginBottom: "2rem", display: "flex", gap: "2rem" }}>
            <div><strong>Scan Date:</strong> {sheet.date}</div>
            <div><strong>Open Positions:</strong> {sheet.open_positions.length} / {sheet.max_positions}</div>
          </div>

          <TradeTable
            title="🔴 Action Required: Sell Orders"
            rows={sheet.exit_orders_for_tomorrow || []}
            columns={exitColumns}
            emptyText="No exits triggered today. Hold current positions."
          />

          <TradeTable
            title="🟢 Action Required: Buy Orders"
            rows={sheet.buy_orders_for_tomorrow || []}
            columns={buyColumns}
            emptyText={sheet.open_positions.length >= 10 ? "Portfolio is at maximum capacity (10/10). Skipping new buys." : "No setups crossed the 60% confidence threshold today."}
          />

          <TradeTable
            title="📋 Current Portfolio (Open Positions)"
            rows={sheet.open_positions || []}
            columns={openColumns}
            emptyText="No open positions. Waiting for setups."
          />
        </>
      )}
    </div>
  );
}
