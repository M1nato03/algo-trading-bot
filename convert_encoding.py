with open("results_advanced_tax.txt", "r", encoding="utf-16le") as f1:
    with open("results_tax.md", "w", encoding="utf-8") as f2:
        f2.write(f1.read())
