import sys
import os
import asyncio
import json
from telethon.sync import TelegramClient
from telethon.tl.functions.contacts import SearchRequest

sys.stdout.reconfigure(encoding='utf-8')

# Load config
SESSION_FILE = "quant_sniper_telegram.session"
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

api_id = os.environ.get("TELEGRAM_API_ID", "")
api_hash = os.environ.get("TELEGRAM_API_HASH", "")

async def search_groups():
    print("Connecting to Telegram...")
    client = TelegramClient('quant_sniper_telegram', int(api_id), api_hash)
    await client.start()

    keywords = ["nifty", "indian stock", "nse bse", "banknifty"]
    found_groups = []

    print("\n🔍 Searching Telegram for public groups...")
    for keyword in keywords:
        print(f"  Searching for: '{keyword}'")
        try:
            # Search globally (limit 10 per keyword)
            result = await client(SearchRequest(
                q=keyword,
                limit=10
            ))
            
            for chat in result.chats:
                # We only want public channels/megagroups with usernames
                if hasattr(chat, 'username') and chat.username:
                    group_data = {
                        "title": getattr(chat, 'title', 'Unknown'),
                        "username": chat.username,
                        "members": getattr(chat, 'participants_count', 'Unknown'),
                        "keyword_matched": keyword
                    }               
                    if group_data not in found_groups: # simple dedupe
                        found_groups.append(group_data)
                        print(f"    ✅ @{chat.username} - {group_data['title']}")
        except Exception as e:
            print(f"    ❌ Error searching '{keyword}': {e}")
            
    await client.disconnect()
    
    # Save to file for easy reading
    with open("telegram_search_results.json", "w", encoding="utf-8") as f:
        json.dump(found_groups, f, indent=2, ensure_ascii=False)
        
    print(f"\n✅ Found {len(found_groups)} public groups. Saved to telegram_search_results.json")

if __name__ == "__main__":
    asyncio.run(search_groups())
