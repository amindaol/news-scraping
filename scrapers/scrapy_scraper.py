
import csv
from pathlib import Path

import scrapy
from scrapy.crawler import CrawlerProcess


INPUT_FILE = Path("data/input/test_articles.csv")
EXTRACTIONS_FILE = Path("data/extracted/extracted_articles.csv")
HTML_FILE = Path("results/html/scrapy_html.csv")

ARTICLE_SELECTORS = {
    "The Guardian": "#maincontent .article-body-commercial-selector",
    "Euronews": ".c-article-content",
    "TechCrunch": ".entry-content",
    "Deutsche Welle": "article",
    "France 24": "article",
}


class NewsSpider(scrapy.Spider):
    name = "news_spider"

    custom_settings = {
        "LOG_LEVEL": "WARNING",
        "DOWNLOAD_TIMEOUT": 15,
        "ROBOTSTXT_OBEY": True,
        "DOWNLOAD_DELAY": 1,
        "HTTPERROR_ALLOWED_CODES": [403],
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.extraction_results = []
        self.html_results = []

    async def start(self):
        with open(INPUT_FILE, newline="", encoding="utf-8") as file:
            articles = list(csv.DictReader(file))

        for article in articles:
            article_id = int(article["id"])
            source = article["source"]
            url = article["url"]

            print(f"Scraping article {article_id}: {source}", flush=True)

            yield scrapy.Request(
                url=url,
                callback=self.parse_article,
                errback=self.handle_error,
                cb_kwargs={
                    "article_id": article_id,
                    "source": source,
                },
            )

    def parse_article(self, response, article_id, source):
        if response.status != 200:
            print(f"  Article {article_id}: HTTP {response.status}")
            return

        # Measure retrieved HTML before extracting article text
        html_length = len(response.text)

        self.html_results.append({
            "article_id": article_id,
            "method": "scrapy",
            "html_length": html_length,
        })

        print(f"  Article {article_id}: Retrieved HTML: {html_length} characters")

        # Select article body based on website HTML structure
        selector = ARTICLE_SELECTORS.get(source, "article")
        article = response.css(selector)

        if not article:
            print(f"  Article {article_id}: Article body not found!")
            return

        # Extract text from paragraphs, including nested elements
        paragraphs = article.css("p")
        extracted_paragraphs = []

        for paragraph in paragraphs:
            parts = paragraph.xpath(".//text()").getall()
            text = " ".join(" ".join(parts).split())

            if text:
                extracted_paragraphs.append(text)

        if not extracted_paragraphs:
            print(f"  Article {article_id}: No text extracted!")
            return

        text = "\n\n".join(extracted_paragraphs)

        self.extraction_results.append({
            "article_id": article_id,
            "method": "scrapy",
            "text": text,
        })

        print(f"  Article {article_id}: Saved {len(text.split())} words")

    def handle_error(self, failure):
        print(f"  Request failed: {failure.value}")

    def closed(self, reason):
        # Replace previous Scrapy extractions
        with EXTRACTIONS_FILE.open("r", newline="", encoding="utf-8") as file:
            existing = list(csv.DictReader(file))

        existing = [
            row for row in existing
            if row["method"] != "scrapy"
        ]

        existing.extend(self.extraction_results)

        with EXTRACTIONS_FILE.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["article_id", "method", "text"],
            )
            writer.writeheader()
            writer.writerows(existing)

        # Save HTML measurements
        HTML_FILE.parent.mkdir(parents=True, exist_ok=True)

        with HTML_FILE.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["article_id", "method", "html_length"],
            )
            writer.writeheader()
            writer.writerows(self.html_results)

        print(f"Saved HTML measurements to {HTML_FILE}")
        print(f"Saved Scrapy extractions to {EXTRACTIONS_FILE}")


if __name__ == "__main__":
    print("Starting Scrapy...", flush=True)

    process = CrawlerProcess(
        settings={
            "LOG_LEVEL": "WARNING",
            "TWISTED_REACTOR": "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        }
    )

    process.crawl(NewsSpider)
    process.start()

    print("Scrapy finished!", flush=True)
