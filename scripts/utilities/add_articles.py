
import csv
from pathlib import Path

path = Path("data/test_articles.csv")

new_articles = [
    (11, "The Guardian", "https://www.theguardian.com/world/2026/nov/02/supermarket-freezers-across-europe-hit-by-second-suspected-cyber-attack"),
    (12, "The Guardian", "https://www.theguardian.com/world/2026/nov/02/hackers-fake-nuclear-chemical-threat-alert-kyiv-ukraine-emergency-app"),
    (13, "Euronews", "https://www.euronews.com/2026/11/02/ukraine-to-channel-up-to-1bn-in-eu-loans-into-joint-defence-projects"),
    (14, "Euronews", "https://www.euronews.com/2026/11/02/why-are-supermarket-fridges-connected-to-the-internet"),
    (15, "BBC News", "https://www.bbc.com/news/articles/cmg47p3edv4do"),
    (16, "BBC News", "https://www.bbc.com/news/articles/cq1kd1nee80eo"),
    (17, "AP News", "https://apnews.com/article/israel-election-arab-parties-qatar-netanyahu-a3df86ebfbe5c64306f21f33e69208e0"),
    (18, "AP News", "https://apnews.com/article/iran-war-us-base-damage-trump-26e0f05e01d6f56ff46f7c1a14384f7c"),
    (19, "Sky News", "https://news.sky.com/story/nine-men-on-trial-accused-of-sexual-offences-against-woman-drugged-and-raped-by-her-husband-13582665"),
    (20, "Sky News", "https://news.sky.com/story/karl-bushby-latest-adventurer-returning-home-after-28-year-walk-from-south-america-to-hull-13606985"),
]

with path.open(encoding="utf-8", newline="") as f:
    reader = csv.DictReader(f)
    columns = reader.fieldnames
    rows = list(reader)

existing_ids = {int(row["id"]) for row in rows}

for article_id, source, url in new_articles:
    if article_id not in existing_ids:
        rows.append({
            "id": article_id,
            "source": source,
            "url": url,
            "title": "",
            "ground_truth": "",
        })

with path.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print(f"Total articles: {len(rows)}")
print(f"Articles needing annotation: {sum(not r['ground_truth'].strip() for r in rows)}")
