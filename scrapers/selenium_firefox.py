import csv
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException
from bs4 import BeautifulSoup


# Paths
input_file = Path("data/input/test_articles.csv")
extractions_file = Path("data/extracted/extracted_articles.csv")
extraction_results = []
html_results = []

# CSS selectors based on website HTML structure
selectors = {
    "The Guardian": "#maincontent .article-body-commercial-selector",
    "Euronews": ".c-article-content",
    "TechCrunch": ".entry-content",
    "Deutsche Welle": "article",
    "France 24": "article",
}

# Configure headless firefox
options = Options()
options.add_argument("--headless")
options.add_argument("--window-size=1920,1080")

# Read articles
with open(input_file, newline="", encoding="utf-8") as file:
    articles = list(csv.DictReader(file))

driver = webdriver.Firefox(options=options)
driver.set_page_load_timeout(30)

try:
    for article in articles:
        article_id = int(article["id"])
        source = article["source"]
        url = article["url"]

        print(f"Scraping article {article_id}: {source}", flush=True)

        try:
            # Open website
            driver.get(url)

            html_length = len(driver.page_source)

            html_results.append({
                "article_id": article_id,
                "method": "selenium_firefox",
                "html_length": html_length,
            })

            print(f"  Retrieved HTML: {html_length} characters")

            if source == "Deutsche Welle":
                elements = driver.find_elements(By.CSS_SELECTOR, "article")

                print(f"Found {len(elements)} article elements")

                for i, element in enumerate(elements):
                    print(
                        f"Article element {i}: "
                        f"{len(element.text.split())} words"
                    )

            # Wait until article paragraphs contain text
            selector = selectors.get(source, "article")

            def article_has_text(driver):
                elements = driver.find_elements(
                    By.CSS_SELECTOR,
                    selector
                )

                for element in elements:
                    paragraphs = element.find_elements(
                        By.TAG_NAME,
                        "p"
                    )

                    if any(p.text.strip() for p in paragraphs):
                        return element

                return False

            article_element = WebDriverWait(
                driver, 15
            ).until(article_has_text)

            # Extract paragraphs from the loaded HTML
            soup = BeautifulSoup(article_element.get_attribute("outerHTML"), "html.parser")

            paragraphs = soup.find_all("p")

            extracted_paragraphs = [
                p.get_text(" ", strip=True)
                for p in paragraphs
                if p.get_text(strip=True)
            ]

            text = "\n\n".join(extracted_paragraphs)

            if not text:
                print("  No text extracted!")
                continue

            # Save extracted text
            extraction_results.append({
                "article_id": article_id,
                "method": "selenium_firefox",
                "text": text,
            })

            print(f"  Saved {len(text.split())} words")

        except TimeoutException:
            print(
                f"  Article {article_id}: "
                "Timed out waiting for article content"
            )

        except Exception as error:
            print(
                f"  Article {article_id}: "
                f"{type(error).__name__}: {error}"
            )

finally:
    driver.quit()

html_output = Path("results/html/selenium_firefox_html.csv")
html_output.parent.mkdir(exist_ok=True)

with html_output.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "html_length"]
    )
    writer.writeheader()
    writer.writerows(html_results)

print(f"Saved HTML measurements to {html_output}")

# Update Firefox results in shared CSV
with extractions_file.open("r", newline="", encoding="utf-8") as file:
    existing = list(csv.DictReader(file))

existing = [
    row for row in existing
    if row["method"] != "selenium_firefox"
]

existing.extend(extraction_results)

with extractions_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["article_id", "method", "text"]
    )
    writer.writeheader()
    writer.writerows(existing)

print(f"Saved Firefox extractions to {extractions_file}")

print("Finished scraping!")