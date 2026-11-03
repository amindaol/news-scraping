import csv
from pathlib import Path
from newspaper import Article

# Paths
input_file = Path("data/input/test_articles.csv")
extractions_file = Path("data/extracted/extracted_articles.csv")
extraction_results = []
html_results = []

# Read articles from CSV
with open(input_file, newline="", encoding="utf-8") as file:
    articles = list(csv.DictReader(file))

# Scrape each article
for article_info in articles:
    article_id = int(article_info["id"])
    source = article_info["source"]
    url = article_info["url"]

    print(f"Scraping article {article_id}: {source}")

    try:
        # Download and parse article
        article = Article(url)
        article.download()
        html_length = len(article.html)
        print(f"  Retrieved HTML: {html_length} characters")
        html_results.append({
            "article_id": article_id,
            "method": "newspaper",
            "html_length": html_length,
        })
        article.parse()

        # Extract article text
        text = article.text.strip()

        if not text:
            print("  No article text extracted!")
            continue

        # Save extracted text
        extraction_results.append({
            "article_id": article_id,
            "method": "newspaper",
            "text": text,
        })

        print(f"  Saved {len(text.split())} words")

    except Exception as error:
        print(f"  Error: {error}")

# Update Newspaper3k results in the shared CSV
with extractions_file.open("r", newline="", encoding="utf-8") as file:
    existing = list(csv.DictReader(file))

# Keep extractions from other methods
existing = [
    row for row in existing
    if row["method"] != "newspaper"
]

existing.extend(extraction_results)

with extractions_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "text"]
    )
    writer.writeheader()
    writer.writerows(existing)

# Save HTML measurements
html_output = Path("results/html/newspaper_html.csv")
html_output.parent.mkdir(parents=True, exist_ok=True)

with html_output.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "html_length"]
    )
    writer.writeheader()
    writer.writerows(html_results)

print(f"Saved HTML measurements to {html_output}")

print("Finished scraping!")