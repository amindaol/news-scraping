# Benchmark article extraction with BeautifulSoup.

import csv
import requests
from bs4 import BeautifulSoup
from pathlib import Path

input_file = Path("data/input/test_articles.csv")
extractions_file = Path("data/extracted/extracted_articles.csv")
html_results = []
extraction_results = []

article_selectors = {
    "The Guardian": "#maincontent .article-body-commercial-selector",
    "Euronews": ".c-article-content",
    "TechCrunch": ".entry-content",
    "France 24": "article",
    "Deutsche Welle": "article",
}

promotion_selectors = (
    '[data-component="newsletter-signup"], '
    '[data-gu-name="newsletter-signup"], '
    '.newsletter-signup'
)

with open(input_file, newline="", encoding="utf-8") as file:
    articles = list(csv.DictReader(file))

for article_info in articles:
    article_id = int(article_info["id"])
    source = article_info["source"]
    url = article_info["url"]

    print(f"Scraping article {article_id}: {source}")

    try:
        response = requests.get(
            url,
            timeout=15,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )
        response.raise_for_status()

        html_length = len(response.text)

        html_results.append({
            "article_id": article_id,
            "method": "beautifulsoup",
            "html_length": html_length,
        })

        print(f"  Retrieved HTML: {html_length} characters")

        soup = BeautifulSoup(response.text, "html.parser")

        selector = article_selectors.get(source, "article")
        article = soup.select_one(selector)

        if article is None:
            print("  Article body not found!")
            continue

        promotions = article.select(promotion_selectors)

        for element in promotions:
            element.decompose()

        print(f"  Removed {len(promotions)} promotional elements")

        paragraphs = article.find_all("p")

        text = "\n\n".join(
            p.get_text(" ", strip=True)
            for p in paragraphs
            if p.get_text(strip=True)
        )

        if not text.strip():
            print("  No article text extracted!")
            continue

        extraction_results.append({
            "article_id": article_id,
            "method": "beautifulsoup",
            "text": text,
        })

        print(f"  Saved {len(paragraphs)} paragraphs")
        print(f"  Extracted {len(text.split())} words")

    except requests.RequestException as error:
        print(f"  Request error: {error}")

    except Exception as error:
        print(f"  Unexpected error: {error}")


html_output = Path("results/html/beautifulsoup_html.csv")
html_output.parent.mkdir(parents=True, exist_ok=True)

with html_output.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "html_length"]
    )
    writer.writeheader()
    writer.writerows(html_results)

print(f"Saved HTML measurements to {html_output}")

with extractions_file.open("r", newline="", encoding="utf-8") as file:
    existing = list(csv.DictReader(file))

existing = [
    row for row in existing
    if row["method"] != "beautifulsoup"
]

existing.extend(extraction_results)

with extractions_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "text"]
    )
    writer.writeheader()
    writer.writerows(existing)

print("Finished scraping!")
