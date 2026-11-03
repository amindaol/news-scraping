
import csv
from pathlib import Path

csv_path = Path("data/test_articles.csv")
backup_path = Path("data/test_articles_backup.csv")

with csv_path.open("r", encoding="utf-8", newline="") as file:
    reader = csv.DictReader(file)
    fieldnames = reader.fieldnames
    articles = list(reader)

# Keep a backup of the original CSV
if backup_path.exists():
    raise FileExistsError(f"Backup already exists: {backup_path}")

backup_path.write_bytes(csv_path.read_bytes())

for article in articles:
    article_id = int(article["id"])
    text_path = Path("data/ground_truth") / f"article_{article_id}.txt"

    if not text_path.exists():
        raise FileNotFoundError(f"Missing article: {text_path}")

    # Replace the file path with the actual article text
    article["ground_truth"] = text_path.read_text(
        encoding="utf-8"
    ).strip()

with csv_path.open("w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(articles)

print(f"Converted {len(articles)} articles to CSV.")
print(f"Backup saved to {backup_path}")
