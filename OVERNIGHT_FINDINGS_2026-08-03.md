# Overnight Rebuild — Survivorship-Free Validation of the Whole Stack
**Run date:** 2026-08-03 · **Scope:** rebuild the data foundation, then re-test every claim on it.

---

## The one-line result

> On survivorship-free NSE data with realistic costs, **neither the 52-week-breakout champion
> nor the Chronos DL ranker beats simply equal-weighting the liquid universe.**
> Passive equal-weight: **+513.1% / CAGR 35.3%**. Best breakout rung: **CAGR 5.4%**.
> The recommended DL config: **−7.4%, i.e. it loses money.**

---

## 1. What was built (this part is durable and worth keeping)

| Asset | Detail |
|---|---|
| **PIT price panel** | 2,940,423 rows · 3,195 symbols · 2020-01-01 → 2025-12-31 · 1,488 trading days |
| **Survivorship coverage** | **643 symbols that stopped trading** (delisted/suspended) are present for the dates they traded |
| **Delivery %** | 89.8% coverage — a genuine feature yfinance does not carry |
| **ISIN** | 95.2% coverage, for rename/merger continuity |
| **Corporate actions** | Adjusted for **1,869 symbols**; only 0.027% unadjusted-jump suspects remain |
| **PIT universe** | Top-200 by trailing 60-day median turnover, recomputed daily |

**Source:** `chartiny/nse-sec-bhavdata-full` is the spine — it carries OHLCV *and* delivery, 2020-2025.
(`nse-cm-bhavcopy` only covers 2024-25 but supplies ISIN.)

**The adjustment trick worth remembering:** `sec_bhavdata_full` reports NSE's own `PREV_CLOSE`,
which the exchange already adjusts for splits/bonuses but *not* ordinary dividends. So

```
factor(t) = PREV_CLOSE(t) / CLOSE(t-1)     # 1.0 normally, exact ratio on ex-date
```

No scraping, no corporate-actions API, authoritative, and it excludes dividends automatically —
exactly the adjustment policy a technical model wants. This kills the yfinance failure mode where a
missed split creates a phantom collapse in the 252-day high and manufactures a fake breakout.

---

## 2. Ablation ladder — 52-week breakout

3,741 events / 330 symbols / 6 years. Triple-barrier labels (+3×ATR TP before −2×ATR SL within 20d).
**25 bps per side (50 bps round-trip)** — the realistic NSE mid-cap figure.

| Rung | Trades | Win | Return | CAGR | MaxDD | Sharpe | top-3 P&L | DSR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 bare 52w breakout | 784 | 47.5% | 7.9% | 1.3% | −43.0% | 0.16 | 253.8% | 0.000 |
| 2 + regime gate | 668 | 47.4% | 16.9% | 2.6% | −33.7% | 0.27 | 165.8% | 0.000 |
| 3 + delivery confirmation | 419 | 46.9% | 4.6% | 0.7% | −15.8% | 0.13 | 290.8% | 0.000 |
| **4 + XGBoost meta-label (WF)** | 242 | **49.6%** | **37.1%** | **5.4%** | **−13.2%** | **0.74** | **53.5%** | 0.002 |
| 5 + TabPFN meta-label (WF) | 24 | 29.2% | −5.3% | −0.9% | −5.7% | −0.44 | −60.7% | 0.000 |

### Three findings that contradict stated priors

1. **The ML layer did the heavy lifting, not the regime gate.** Gate: Calmar 0.2→0.5.
   XGBoost meta-label: 0.5→**2.8**, Sharpe 0.27→0.74, concentration 165.8%→53.5%.
   It is the only layer that changed the *shape* of returns, not just the size.
2. **Delivery-% confirmation HURT.** High-delivery breakouts win **32.4%** vs low-delivery **36.7%**.
   The "real accumulation vs intraday churn" hypothesis is false on this data.
3. **TabPFN lost to XGBoost in its own best case** (3,729 events, ~10 features — dead centre of the
   regime where it should win). It took 24 trades and lost money. **No DL edge in this stack.**

`top-3 P&L share > 100%` on rungs 1-3 means the other 300+ names **collectively lost money**.
DSR ≈ 0.002 = effectively zero statistical confidence.

---

## 3. Chronos DL ranker on clean data — the retraction

| Config | Return | CAGR | MaxDD | Sharpe | Calmar |
|---|--:|--:|--:|--:|--:|
| **equal-weight PIT universe (benchmark)** | **+513.1%** | **35.3%** | −41.3% | — | — |
| ctx256 / h42 / top-10 | +126.4% | 14.6% | −29.7% | 0.73 | 4.3 |
| ctx256 / h42 / top-20 | +119.7% | 14.0% | −30.4% | 0.72 | 3.9 |
| ctx256 / h21 / top-10 | +89.6% | 11.3% | −35.7% | 0.59 | 2.5 |
| **ctx256 / h42 / top-3** (the config I recommended) | **−7.4%** | **−1.3%** | **−55.1%** | 0.05 | −0.1 |

**Every configuration loses to passive.** The DL ranker has **negative alpha** — it destroys value
versus naive equal-weighting of the same universe.

The top-3 concentration that "produced" 1565% on survivor data is the **worst** setting on clean
data (2022: −37.6%). Concentration amplified survivorship bias; it was never signal.

---

## 4. How the inflated numbers were produced

| Claim | Reality | Mechanism |
|---|---|---|
| PA52 champion **1004%** | ~5.4% CAGR best rung on clean data | survivorship + **2.03× mean / 2.85× peak leverage** + non-compounding P&L-vs-static-base + **102.8% of profit unrealized** (52 never-closed trades) |
| DL ranker **1426%** | **−7.4%** | 88% survivorship (71 hand-picked survivors vs 3,195 real symbols) |
| DL "tuned" configs | overfit | Optuna picked `volskip`+42d every time; OOS −15.4% vs untuned +37.6% |

---

## 5. What is actually worth keeping

- **The data pipeline.** Survivorship-free, CA-adjusted, delivery-enriched, PIT universe. Everything
  above is only knowable because it exists.
- **XGBoost meta-labeling.** The single most valuable modelling layer found: it more than
  quintupled Calmar and cut concentration in half. Worth keeping *as a filter on a better primary*.
- **The regime gate.** Modest but real and free.
- **Triple-barrier labelling.** Mirrors the actual exits; fixed-horizon labels do not.

## 6. What should be dropped

- **Delivery-% confirmation** as a breakout filter — tested, it hurts.
- **TabPFN / Chronos as rankers** — negative alpha, and TabPFN loses in its own best regime.
- **Top-3 concentration** — a survivorship amplifier, not an edge.
- **Any number computed on `approved_universe.json`** — that file is a curated list of today's
  winners. Every backtest built on it, including the Arena's, is inflated.

## 7. Honest caveats

- **Start-date bias:** 2020-2025 is anchored near the COVID bottom, so the passive benchmark
  (+513%) is itself flattered. But the *relative* ranking — passive beats everything we built — is
  the robust part.
- **Panel ends 2025-12-31**; 2026 H1 is not covered by the mirror.
- **Liquidity universe ≠ index membership.** Top-200-by-turnover is a defensible NIFTY-200 proxy,
  but it is not the official index.
- **Costs at 25 bps/side** are realistic for mid-caps; large-caps would be cheaper and would lift
  every row slightly.

---

## 8. Recommended next step

The uncomfortable but correct conclusion: **stop hunting for a config and fix the premise.**
Nothing tested beats equal-weighting the liquid universe. The productive directions are:

1. **Benchmark-relative research.** Measure every strategy as alpha *over* equal-weight PIT
   universe, not as absolute return. Most of this project's history measured the wrong thing.
2. **Use XGBoost meta-labeling on a primary that actually has edge** — the meta-layer works; the
   breakout primary does not.
3. **Re-run the entire Arena on this panel.** Every certified number in `docs/strategy_dossiers/`
   was computed on the biased universe and needs re-certification.

*Artifacts: `scratchpad/panel/{raw,adj}_panel.parquet`, `events.parquet`, `px.parquet`,
`ablation.json`, `ranker_clean.json`, `pit_test.json`. Scripts `p1_ingest.py` … `p5_ranker_clean.py`.*
