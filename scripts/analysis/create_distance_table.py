
import csv
from pathlib import Path

evaluation_dir = Path("results/evaluation")
output_dir = Path("results/tables")
output_dir.mkdir(parents=True, exist_ok=True)
methods = [
    "beautifulsoup",
    "newspaper",
    "newsplease",
    "scrapy",
    "selenium_chrome",
    "selenium_firefox",
]

with (evaluation_dir / "evaluation.csv").open(encoding="utf-8", newline="") as f:
    evaluations = list(csv.DictReader(f))

articles = {}

for row in evaluations:
    article_id = row["article_id"]

    if article_id not in articles:
        articles[article_id] = {
            "article_id": article_id,
            "article_url": row["article_url"],
        }

    method = row["method"]
    if method not in methods:
        continue

    if row["status"].strip().lower() == "extracted":
        articles[article_id][f"{method}_levenshtein_distance"] = row[
            "levenshtein_distance"
        ]
        articles[article_id][f"{method}_sequence_matcher_distance"] = (
            round(1 - float(row["sequence_matcher_similarity"]), 4)
        )

columns = ["article_id", "article_url"]
for method in methods:
    columns += [
        f"{method}_levenshtein_distance",
        f"{method}_sequence_matcher_distance",
    ]

output = output_dir / "distance_table.csv"

with output.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    for article_id in sorted(articles, key=int):
        writer.writerow(articles[article_id])

print(f"Created {output}")
print(f"Articles: {len(articles)}")
print(f"Methods: {len(methods)}")
