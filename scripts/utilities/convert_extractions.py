
import csv
from pathlib import Path

input_dir = Path("data/extracted")
output_file = Path("data/extracted_articles.csv")

with output_file.open("w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["article_id", "method", "text"])

    for file in sorted(input_dir.glob("*.txt")):
        method, article_id = file.stem.rsplit("_", 1)
        text = file.read_text(encoding="utf-8")

        writer.writerow([int(article_id), method, text])

print(f"Saved extractions to {output_file}")
