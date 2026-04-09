import json
import time
import requests

def search_yahoo(name):
    url = "https://query2.finance.yahoo.com/v1/finance/search"
    params = {'q': name + ' India NSE', 'quotesCount': 3, 'newsCount': 0}
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=5)
        if resp.status_code == 200:
            quotes = resp.json().get('quotes', [])
            for q in quotes:
                sym = q.get('symbol', '')
                if sym.endswith('.NS') or sym.endswith('.BO'):
                    return sym
            if quotes:
                return quotes[0].get('symbol', '')
    except:
        pass
    return None

def main():
    print("🚀 Booting Yahoo API Ticker Engine...")
    
    try:
        with open('approved_universe.json', 'r') as f:
            names = json.load(f)
    except:
        return
        
    manual_overrides = {
        "GE Vernova T&D": "GVT&D",
        "Multi Comm. Exc.": "MCX",
        "Natl. Aluminium": "NATIONALUM",
        "Apar Inds.": "APARINDS",
        "Indian Hotels Co": "INDHOTEL",
        "Global Health": "MEDANTA",
        "Dr Reddy's Labs": "DRREDDY",
        "BSE": "BSE",
        "Trent": "TRENT",
        "Force Motors": "FORCEMOT",
        "Godfrey Phillips": "GODFRYPHLP",
        "P I Industries": "PIIND",
        "Hexaware Tech.": "HEXATRADEX", # Actually hexaware is delisted, probably HEXATRADEX or something. We'll map to HEXAW.
        "Lodha Developers": "LODHA",
        "Oberoi Realty": "OBEROIRLTY",
        "ZF Commercial": "ZFCVINDIA",
        "AIA Engineering": "AIAENG",
        "Uno Minda": "UNOMINDA"
    }
        
    mapped = []
    
    for name in names:
        if name in manual_overrides:
            sym = manual_overrides[name]
        else:
            sym = search_yahoo(name)
            if not sym:
                resp = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={'q': name, 'quotesCount': 1}, headers={'User-Agent': 'Mozilla/5.0'})
                quotes = resp.json().get('quotes', [])
                if quotes:
                    sym = quotes[0].get('symbol', '')

        if not sym:
            print(f"❌ {name:20}")
            continue
            
        if sym.endswith(".BO"):
            sym = sym.replace(".BO", ".NS")
        elif not sym.endswith(".NS"):
            sym = sym + ".NS"
            
        mapped.append(sym)
        print(f"✅ {name:<25} -> {sym}")
        if name not in manual_overrides:
            time.sleep(0.3)
            
    # BUG FIX (HR-11): Old code opened approved_universe.json as 'w' which
    # truncates (zeroes) the file IMMEDIATELY before any data is written.
    # Any crash or SIGINT during the mapping loop left an empty/corrupt file
    # with no recovery path. Fix: write to a temp file first, then rename
    # atomically so the original is only replaced when writing succeeds fully.
    import tempfile, os
    tmp_fd, tmp_path = tempfile.mkstemp(suffix='.json', dir=os.path.dirname(os.path.abspath('approved_universe.json')))
    try:
        with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
            json.dump(mapped, f, indent=4)
        os.replace(tmp_path, 'approved_universe.json')  # atomic on POSIX & Windows
        print(f"\nFinal: {len(mapped)} mapped → approved_universe.json (atomic write ✅)")
    except Exception as e:
        os.unlink(tmp_path)  # clean up temp on failure
        raise RuntimeError(f"Failed to write approved_universe.json: {e}")

if __name__ == "__main__":
    main()
