
import csv
import json
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import feedparser
from bs4 import BeautifulSoup
from newspaper import Article
from pymongo import MongoClient
from selenium import webdriver

# Direct execution adds scripts/rss to the import path.
project_root = str(Path(__file__).resolve().parents[2])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from entity_extraction import extract_mentions, make_extraction_record


def format_publication_date(entry):
    date_string = entry.get("published") or entry.get("updated")

    if not date_string:
        return ""

    try:
        try:
            date = datetime.fromisoformat(date_string)
        except ValueError:
            date = parsedate_to_datetime(date_string)

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date.astimezone(timezone.utc).isoformat()

    except (TypeError, ValueError, IndexError):
        return date_string


def is_video_page(html):
    soup = BeautifulSoup(html, "html.parser")
    types = set()

    def collect_types(obj):
        if isinstance(obj, dict):
            schema_type = obj.get("@type", [])

            if isinstance(schema_type, str):
                types.add(schema_type)
            elif isinstance(schema_type, list):
                types.update(
                    t for t in schema_type if isinstance(t, str)
                )

            for value in obj.values():
                collect_types(value)

        elif isinstance(obj, list):
            for item in obj:
                collect_types(item)

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.get_text())
            collect_types(data)
        except (json.JSONDecodeError, TypeError):
            continue

    return "VideoObject" in types and not (
        "NewsArticle" in types or "Article" in types
    )


def fetch_feed_entries(url):
    """Return usable entries, an empty list for a valid empty feed, or None on failure."""
    try:
        feed = feedparser.parse(url)
    except Exception as error:
        print(f"RSS fetch failed for {url}: {error}", file=sys.stderr)
        return None

    status = feed.get("status")
    if status is not None and status >= 400:
        print(f"RSS fetch failed for {url}: HTTP {status}", file=sys.stderr)
        return None

    entries = feed.get("entries", [])
    if feed.get("bozo"):
        error = feed.get("bozo_exception") or "invalid feed response"
        print(f"RSS fetch or parsing error for {url}: {error}", file=sys.stderr)
        if not entries:
            return None
    elif not entries and not feed.get("version") and status != 304:
        print(f"RSS parsing failed for {url}: response is not a recognised feed", file=sys.stderr)
        return None

    if not entries:
        print(f"RSS feed returned no entries: {url}")
    return entries


rss_file = Path("scripts/rss/rss_feeds.csv")

with rss_file.open("r", encoding="utf-8", newline="") as file:
    reader = csv.DictReader(file)
    rss_urls = [
        row["url"].strip()
        for row in reader
        if row["url"].strip()
    ]

entries = []
successful_feeds = 0

for rss_url in rss_urls:
    feed_entries = fetch_feed_entries(rss_url)
    if feed_entries is not None:
        successful_feeds += 1
        entries.extend(feed_entries)

if not successful_feeds:
    print(f"No RSS feeds could be collected ({len(rss_urls)} attempted).", file=sys.stderr)
    sys.exit(1)

print(f"Found {len(entries)} RSS entries")

fetched_at = datetime.now(timezone.utc).isoformat()

output_file = Path("data/rss/rss_metadata.csv")
output_file.parent.mkdir(parents=True, exist_ok=True)

with output_file.open("w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "url",
            "title",
            "description",
            "author",
            "publication_date",
            "fetched_at",
        ],
    )

    writer.writeheader()

    for entry in entries:
        writer.writerow({
            "url": entry.get("link", ""),
            "title": entry.get("title", ""),
            "description": entry.get("summary", ""),
            "author": entry.get("author", ""),
            "publication_date": format_publication_date(entry),
            "fetched_at": fetched_at,
        })

print(f"Saved {len(entries)} RSS entries to {output_file}")

if not entries:
    print("No RSS entries to process.")
    sys.exit(0)

client = MongoClient("mongodb://localhost:27017/")
collection = client["news_scraping"]["articles"]
collection.create_index("url", unique=True)
driver = None

saved = 0
skipped = 0
failed = 0

try:
    for entry in entries:
        url = entry.get("link", "")

        if not url:
            continue

        # Skip known audio and video URL paths
        if any(
            path in url
            for path in [
                "/sounds/",
                "/iplayer/",
                "/video/",
                "/videos/",
                "/tv-shows/",
            ]
        ):
            skipped += 1
            continue

        # Skip articles already stored in MongoDB
        if collection.find_one({"url": url}):
            skipped += 1
            continue

        if driver is None:
            options = webdriver.ChromeOptions()
            options.add_argument("--headless=new")
            driver = webdriver.Chrome(options=options)

        try:
            driver.get(url)
            html = driver.page_source

            # Skip video-only pages based on structured metadata
            if is_video_page(html):
                skipped += 1
                print(f"Skipped video page (Schema.org): {url}")
                continue

            # Extract article text
            article = Article(url)
            article.html = html
            article.parse()
            text = article.text.strip()

            # Keep existing fallback video filter
            if "Video by:" in text and "video player" in text:
                skipped += 1
                print(f"Skipped video page: {url}")
                continue

            if not text:
                failed += 1
                print(f"No text: {url}")
                continue

            article_document = {
                "url": url,
                "title": entry.get("title", ""),
                "description": entry.get("summary", ""),
                "author": entry.get("author", ""),
                "publication_date": format_publication_date(entry),
                "fetched_at": fetched_at,
                "text": text,
                "scraped_at": datetime.now(timezone.utc).isoformat(),
            }
            try:
                mentions = next(extract_mentions([text]))
                article_document["entity_extraction"] = make_extraction_record(mentions)
            except Exception as error:
                print(f"Entity extraction failed for {url}: {error}", file=sys.stderr)

            # Save new article to MongoDB
            result = collection.update_one(
                {"url": url},
                {"$setOnInsert": article_document},
                upsert=True,
            )

            if result.upserted_id is not None:
                saved += 1
                print(
                    f"Saved: {entry.get('title', '')} "
                    f"({len(text.split())} words)"
                )
            else:
                skipped += 1

        except Exception as error:
            failed += 1
            print(f"Failed: {url}: {error}")

finally:
    if driver is not None:
        driver.quit()
    client.close()

print(f"Done. Saved: {saved}, skipped: {skipped}, failed: {failed}")
