# Compare browser retrieval with four article extractors.

import csv
from pathlib import Path

from newsplease import NewsPlease
from selenium import webdriver
from scrapy import Selector
from bs4 import BeautifulSoup
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from newspaper import Article

INPUT_FILE = Path("data/input/test_articles.csv")
OUTPUT_FILE = Path("results/selenium_combinations_all_four.csv")

def create_driver(browser):
    if browser == "chrome":
        options = ChromeOptions()
        options.add_argument("--headless=new")
        driver = webdriver.Chrome(options=options)
    else:
        options = FirefoxOptions()
        options.add_argument("-headless")
        driver = webdriver.Firefox(options=options)

    driver.set_page_load_timeout(30)
    return driver


def extract_with_newspaper(url, html):
    article = Article(url)
    article.html = html
    article.parse()
    return article.text.strip()

def extract_with_newsplease(url, html):
    article = NewsPlease.from_html(html, url=url)
    return (article.maintext or "").strip()

def extract_with_scrapy(url, html):
    selector = Selector(text=html)

    paragraphs = selector.css("article p::text").getall()

    return "\n\n".join(
        paragraph.strip()
        for paragraph in paragraphs
        if paragraph.strip()
    )

def extract_with_beautifulsoup(url, html):
    soup = BeautifulSoup(html, "html.parser")

    paragraphs = soup.select("article p")

    return "\n\n".join(
        p.get_text(" ", strip=True)
        for p in paragraphs
        if p.get_text(strip=True)
    )

with INPUT_FILE.open(newline="", encoding="utf-8") as file:
    articles = list(csv.DictReader(file))

results = []

for browser in ["chrome", "firefox"]:
    print(f"\n--- Selenium {browser}: All four extractors ---")

    driver = create_driver(browser)

    try:
        for article in articles:
            article_id = article["id"]
            url = article["url"]

            try:
                driver.get(url)
                html = driver.page_source


                for method, extractor in [
                    ("beautifulsoup", extract_with_beautifulsoup),
                    ("newspaper", extract_with_newspaper),
                    ("newsplease", extract_with_newsplease),
                    ("scrapy", extract_with_scrapy),
                ]:
                    try:
                        text = extractor(url, html)

                        results.append({
                            "article_id": article_id,
                            "method": f"selenium_{browser}_{method}",
                            "text": text,
                            "html_length": len(html),
                            "status": "extracted" if text else "failed",
                        })

                        print(
                            f"Article {article_id} ({method}): "
                            f"{len(text.split())} words"
                        )

                    except Exception as error:
                        results.append({
                            "article_id": article_id,
                            "method": f"selenium_{browser}_{method}",
                            "text": "",
                            "html_length": len(html),
                            "status": "failed",
                        })
                        print(
                            f"Article {article_id} ({method}): "
                            f"FAILED ({error})"
                        )


            except Exception as error:
                for method in ["beautifulsoup", "newspaper", "newsplease", "scrapy"]:
                    results.append({
                        "article_id": article_id,
                        "method": f"selenium_{browser}_{method}",
                        "text": "",
                        "html_length": "",
                        "status": "failed",
                    })

                print(f"Article {article_id}: FAILED ({error})")

    finally:
        driver.quit()

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "article_id",
            "method",
            "text",
            "html_length",
            "status",
        ],
    )
    writer.writeheader()
    writer.writerows(results)

print(f"\nSaved {len(results)} results to {OUTPUT_FILE}")
