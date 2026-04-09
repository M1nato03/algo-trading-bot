import os
import sys
import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv()

API_KEY = os.getenv("STOCKINSIGHTS_API_KEY")
BASE_URL = "https://stockinsights-ai-main-95a26a0.zuplo.app/api/in/v0/documents/announcement"
headers = {"Authorization": f"Bearer {API_KEY}"}

# Fetch 5 recent announcements for RELIANCE
response = requests.get(BASE_URL, headers=headers, 
                        params={"ticker": "RELIANCE", "limit": 5})
data = response.json()

print(f"Total results: {len(data.get('data', []))}")
print(f"\nAll keys in ai_insights:")

for i, item in enumerate(data.get('data', [])[:5]):
    print(f"\n--- Announcement {i+1} ---")
    print(f"Company: {item.get('company_name')}")
    print(f"Date: {item.get('published_date')}")
    print(f"ai_insights keys: {list(item.get('ai_insights', {}).keys())}")
    print(f"Full ai_insights: {item.get('ai_insights')}")
