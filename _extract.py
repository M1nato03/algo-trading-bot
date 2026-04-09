"""Extract summary tables from results file."""
with open("bear_dip_buyer_v4_summary.txt", "r", encoding="utf-8") as f:
    text = f.read()

# Find the summary section
marker = "WALK-FORWARD SUMMARY"
idx = text.find(marker)
if idx >= 0:
    summary = text[idx:]
    # Write to a clean file
    with open("bear_summary_v4.txt", "w", encoding="utf-8") as out:
        out.write(summary)
    print(f"Extracted {len(summary)} chars to bear_summary_v4.txt")
else:
    print("Summary marker not found!")
    # Check what we have
    print(f"Total file length: {len(text)} chars")
    print(f"Last 500 chars:\n{text[-500:]}")
