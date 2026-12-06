# Benchmark article extraction with NewsPlease.

import csv
from pathlib import Path
from newsplease import NewsPlease

import datetime
from newsplease.crawler.simple_crawler import SimpleCrawler

input_file = Path("data/input/test_articles.csv")
extractions_file = Path("data/extracted/extracted_articles.csv")
extraction_results = []
html_results = []
html_file = Path("results/html/newsplease_html.csv")
html_file.parent.mkdir(parents=True, exist_ok=True)

with open(input_file, newline="", encoding="utf-8") as file:
    articles = list(csv.DictReader(file))

for article_info in articles:
    article_id = int(article_info["id"])
    source = article_info["source"]
    url = article_info["url"]

    print(f"Scraping article {article_id}: {source}")

    try:
        html = SimpleCrawler.fetch_url(url)

        if not html:
            print("  HTML retrieval failed!")
            continue

        html_length = len(html)
        print(f"  Retrieved HTML: {html_length} characters")

        html_results.append({
            "article_id": article_id,
            "method": "newsplease",
            "html_length": html_length,
        })

        download_date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        article = NewsPlease.from_html(html, url, download_date)

        if article is None or isinstance(article, dict):
            print("  Article extraction failed!")
            continue

        text = (article.maintext or "").strip()

        if not text:
            print("  No article text extracted!")
            continue

        extraction_results.append({
            "article_id": article_id,
            "method": "newsplease",
            "text": text,
        })

        print(f"  Saved {len(text.split())} words")

    except Exception as error:
        print(f"  Error: {error}")


with extractions_file.open("r", newline="", encoding="utf-8") as file:
    existing = list(csv.DictReader(file))

existing = [
    row for row in existing
    if row["method"] != "newsplease"
]

existing.extend(extraction_results)

with extractions_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "text"]
    )
    writer.writeheader()
    writer.writerows(existing)

with html_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "html_length"]
    )
    writer.writeheader()
    writer.writerows(html_results)

print(f"Saved HTML measurements to {html_file}")

print("Finished scraping!")
