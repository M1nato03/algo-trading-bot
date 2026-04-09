"""
sector_map.py — Single Source of Truth for Sector Classification
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BUG FIX (M7): SECTOR_MAP was duplicated across 7+ files with inconsistent
entries. The same stock could be classified differently in different strategy
files, meaning the sector-cap rule (max 2 per sector) was applied
inconsistently — stocks missing from a file's local SECTOR_MAP fell back to
using their ticker name as the sector, effectively bypassing the cap.

Fix: Centralise into this single file and import everywhere.
     Side effect: May slightly change backtest results for strategies that had
     incomplete sector maps (intended — cap was not being enforced correctly).

Import with:
    from sector_map import SECTOR_MAP, MAX_PER_SECTOR

Built by: Jenil (IITRAM) — Algo Trading Learning Portfolio
"""

MAX_PER_SECTOR = 2

SECTOR_MAP = {
    # ── Banking ──────────────────────────────────────────────
    "HDFCBANK":    "BANKING",
    "ICICIBANK":   "BANKING",
    "AXISBANK":    "BANKING",
    "KOTAK":       "BANKING",
    "KOTAKBANK":   "BANKING",
    "SBIN":        "BANKING",
    "INDUSINDBK":  "BANKING",
    "BANKBARODA":  "BANKING",
    "CANBK":       "BANKING",
    "PNB":         "BANKING",
    "IDFCFIRSTB":  "BANKING",
    "FEDERALBNK":  "BANKING",
    "CUB":         "BANKING",
    "INDIANB":     "BANKING",
    "UNIONBANK":   "BANKING",

    # ── IT / Software ─────────────────────────────────────────
    "TCS":         "IT",
    "INFY":        "IT",
    "WIPRO":       "IT",
    "LTIM":        "IT",
    "HCLTECH":     "IT",
    "TECHM":       "IT",
    "MPHASIS":     "IT",
    "COFORGE":     "IT",
    "PERSISTENT":  "IT",
    "KPITTECH":    "IT",
    "TATAELXSI":   "IT",
    "NAUKRI":      "IT",
    "OFSS":        "IT",
    "BSOFT":       "IT",

    # ── Energy / Oil & Gas ────────────────────────────────────
    "RELIANCE":    "ENERGY",
    "ONGC":        "ENERGY",
    "IOC":         "ENERGY",
    "GAIL":        "ENERGY",
    "IGL":         "ENERGY",
    "MGL":         "ENERGY",
    "PETRONET":    "ENERGY",
    "ADANIGREEN":  "ENERGY",

    # ── FMCG ─────────────────────────────────────────────────
    "HINDUNILVR":  "FMCG",
    "NESTLEIND":   "FMCG",
    "BRITANNIA":   "FMCG",
    "DABUR":       "FMCG",
    "MARICO":      "FMCG",
    "GODREJCP":    "FMCG",
    "COLPAL":      "FMCG",
    "TATACONSUM":  "FMCG",
    "UBL":         "FMCG",
    "RAJESHEXPO":  "FMCG",

    # ── Financials / NBFC ─────────────────────────────────────
    "BAJFIN":      "FINANCIAL",
    "BAJFINANCE":  "FINANCIAL",
    "BAJAJFINSV":  "FINANCIAL",
    "SBILIFE":     "FINANCIAL",
    "HDFCLIFE":    "FINANCIAL",
    "CHOLAFIN":    "FINANCIAL",
    "SHRIRAMFIN":  "FINANCIAL",
    "MUTHOOTFIN":  "FINANCIAL",
    "MANAPPURAM":  "FINANCIAL",
    "ICICIGI":     "FINANCIAL",
    "SBICARD":     "FINANCIAL",
    "MFSL":        "FINANCIAL",
    "LICHSGFIN":   "FINANCIAL",
    "LICI":        "FINANCIAL",
    "NAM-INDIA":   "FINANCIAL",
    "HDFCAMC":     "FINANCIAL",
    "CANFINHOME":  "FINANCIAL",

    # ── Automobile ────────────────────────────────────────────
    "MARUTI":      "AUTO",
    "EICHERMOT":   "AUTO",
    "M&M":         "AUTO",
    "HEROMOTOCO":  "AUTO",
    "BAJAJ-AUTO":  "AUTO",
    "TATAMOTORS":  "AUTO",
    "ASHOKLEY":    "AUTO",
    "MOTHERSON":   "AUTO",
    "ESCORTS":     "AUTO",
    "TVSMOTOR":    "AUTO",
    "BALKRISIND":  "AUTO",
    "EXIDEIND":    "AUTO",
    "MRF":         "AUTO",

    # ── Pharma ───────────────────────────────────────────────
    "SUNPHARMA":   "PHARMA",
    "DRREDDY":     "PHARMA",
    "CIPLA":       "PHARMA",
    "DIVISLAB":    "PHARMA",
    "AUROPHARMA":  "PHARMA",
    "LUPIN":       "PHARMA",
    "BIOCON":      "PHARMA",
    "GLENMARK":    "PHARMA",
    "IPCALAB":     "PHARMA",
    "LAURUSLABS":  "PHARMA",
    "GLAND":       "PHARMA",
    "SYNGENE":     "PHARMA",
    "TORNTPHARM":  "PHARMA",
    "ALKEM":       "PHARMA",
    "ZYDUSLIFE":   "PHARMA",
    "LALPATHLAB":  "PHARMA",
    "METROPOLIS":  "PHARMA",

    # ── Healthcare ────────────────────────────────────────────
    "APOLLOHOSP":  "HEALTHCARE",
    "FORTIS":      "HEALTHCARE",
    "MAXHEALTH":   "HEALTHCARE",
    "STAR":        "HEALTHCARE",

    # ── Metals & Mining ───────────────────────────────────────
    "JSWSTEEL":    "METALS",
    "TATASTEEL":   "METALS",
    "HINDALCO":    "METALS",
    "COALINDIA":   "METALS",
    "VEDL":        "METALS",
    "NMDC":        "METALS",
    "SAIL":        "METALS",
    "NATIONALUM":  "METALS",
    "JINDALSTEL":  "METALS",
    "JSL":         "METALS",

    # ── Infrastructure ───────────────────────────────────────
    "ADANIENT":    "INFRA",
    "LT":          "INFRA",
    "GMRINFRA":    "INFRA",
    "CONCOR":      "INFRA",
    "IRCTC":       "INFRA",
    "IRFC":        "INFRA",
    "ADANIPORTS":  "INFRA",

    # ── Cement ───────────────────────────────────────────────
    "ULTRACEMCO":  "CEMENT",
    "ACC":         "CEMENT",
    "AMBUJACEM":   "CEMENT",
    "RAMCOCEM":    "CEMENT",
    "JKCEMENT":    "CEMENT",

    # ── Power ─────────────────────────────────────────────────
    "POWERGRID":   "POWER",
    "NTPC":        "POWER",
    "TATAPOWER":   "POWER",
    "PFC":         "POWER",
    "REC":         "POWER",
    "ADANIPOWER":  "POWER",
    "TORNTPOWER":  "POWER",
    "SUZLON":      "POWER",
    "INDUSTOWER":  "POWER",

    # ── Consumer Discretionary ────────────────────────────────
    "ASIANPAINT":  "CONSUMER",
    "TITAN":       "CONSUMER",
    "DMART":       "CONSUMER",
    "JUBLFOOD":    "CONSUMER",
    "TRENT":       "CONSUMER",
    "PAGEIND":     "CONSUMER",
    "BATAINDIA":   "CONSUMER",
    "CROMPTON":    "CONSUMER",
    "VOLTAS":      "CONSUMER",
    "HAVELLS":     "CONSUMER",
    "WHIRLPOOL":   "CONSUMER",
    "INDHOTEL":    "CONSUMER",
    "KALYANKJIL":  "CONSUMER",
    "BERGEPAINT":  "CONSUMER",

    # ── Telecom ───────────────────────────────────────────────
    "BHARTIARTL":  "TELECOM",
    "IDEA":        "TELECOM",
    "TATACOMM":    "TELECOM",

    # ── Chemicals ────────────────────────────────────────────
    "PIDILITIND":  "CHEMICALS",
    "UPL":         "CHEMICALS",
    "SRF":         "CHEMICALS",
    "DEEPAKNTR":   "CHEMICALS",
    "NAVINFLUOR":  "CHEMICALS",
    "PIIND":       "CHEMICALS",
    "COROMANDEL":  "CHEMICALS",
    "APLLTD":      "CHEMICALS",
    "TATACHEM":    "CHEMICALS",

    # ── Real Estate ───────────────────────────────────────────
    "DLF":         "REALESTATE",
    "GODREJPROP":  "REALESTATE",
    "OBEROIRLTY":  "REALESTATE",
    "PHOENIXLTD":  "REALESTATE",

    # ── Defence ───────────────────────────────────────────────
    "HAL":         "DEFENCE",
    "BEL":         "DEFENCE",

    # ── Capital Goods / Engineering ───────────────────────────
    "BHEL":        "ENGINEERING",
    "ABB":         "CAPGOODS",
    "SIEMENS":     "CAPGOODS",
    "CUMMINSIND":  "CAPGOODS",
    "BOSCHLTD":    "CAPGOODS",
    "HONAUT":      "CAPGOODS",
    "POLYCAB":     "CAPGOODS",

    # ── Building Materials ────────────────────────────────────
    "ASTRAL":      "BUILDING",

    # ── Exchange ──────────────────────────────────────────────
    "IEX":         "EXCHANGE",
    "MCX":         "EXCHANGE",

    # ── Media ─────────────────────────────────────────────────
    "SUNTV":       "MEDIA",
    "ZEEL":        "MEDIA",
}
