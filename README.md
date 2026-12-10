# News Scraping Dashboard

This project collects news articles from RSS feeds, compares article extraction methods, stores articles in MongoDB and provides an interactive dashboard for exploring news coverage, entities and topics. The supplied database snapshot contains 3,310 articles from seven news sources.

## 1. Prerequisites

- Python 3.13 (tested with 3.13.2).
- MongoDB 8, either locally installed or running in Docker. Install Docker if using the Docker instructions below.
- MongoDB Database Tools (`mongoimport` and `mongoexport`) if using a local MongoDB installation; these tools were available in the tested Docker container.
- Google Chrome for collecting new articles.
- Internet access for dependency installation, article collection and loading the D3 visualizations.

## 2. Installation

Extract the supplied project ZIP archive and open a terminal in the project root (the directory containing `requirements.txt`).

On macOS or Linux:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

On Windows (PowerShell):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the dependencies and English spaCy model:

```bash
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## 3. Database setup and import

The application expects MongoDB at `mongodb://localhost:27017/`, with database `news_scraping` and collection `articles`.

If using Docker, create and start a MongoDB container:

```bash
docker run -d --name news-mongodb -p 127.0.0.1:27017:27017 -v news-mongodb-data:/data/db mongo:8
```

If this container already exists but is stopped, use `docker start news-mongodb` instead. If using a local MongoDB installation, start that service instead of Docker. Wait until MongoDB is ready before importing.

The supplied export is `database_export/articles.json`. Import it once into an empty target collection. If the collection already contains data, do not repeat the import blindly or delete existing data.

**Docker (macOS/Linux):**

```bash
docker exec -i news-mongodb mongoimport --db=news_scraping --collection=articles --jsonArray < database_export/articles.json
```

**Docker (Windows PowerShell alternative):**

```powershell
docker cp database_export/articles.json news-mongodb:/tmp/articles.json
docker exec news-mongodb mongoimport --db=news_scraping --collection=articles --file=/tmp/articles.json --jsonArray
```

**Local MongoDB with Database Tools:**

```bash
mongoimport --db=news_scraping --collection=articles --file=database_export/articles.json --jsonArray
```

Restore the unique URL index (JSON exports do not include indexes):

```bash
python -c "from pymongo import MongoClient; MongoClient('mongodb://localhost:27017/')['news_scraping']['articles'].create_index('url', unique=True)"
```

Verify the imported article count:

```bash
python -c "from pymongo import MongoClient; print(MongoClient('mongodb://localhost:27017/')['news_scraping']['articles'].count_documents({}))"
```

Expected count for the supplied snapshot: `3310`.

## 4. Start the dashboard

```bash
python -m streamlit run dashboard/app.py
```

Open <http://localhost:8501> in a browser. Select **All time** and all available sources to explore the full snapshot. New article collection is not required.

## 5. User guide

### Article overview and source distribution

Use **Time range** to select All time, Last hour, Last 24 hours or Last 7 days. Use **Selected sources** to select individual sources, Select all or Clear all. These filters apply to the dashboard analyses. Recent time ranges may be empty when using a historical snapshot.

![Dashboard overview](docs/screenshots/dashboard_overview.png)

*Figure 1. Dashboard overview with article count, filters and article distribution by source.*

Select **Over time** to compare article counts by publication date and source.

![Articles over time](docs/screenshots/articles_over_time.png)

*Figure 2. Article distribution over time.*

### Entity and topic analysis

Under **How to show mentions**, select one of the four visualization modes. The bar chart and static tag cloud show up to 20 frequently mentioned entities and predefined topics.

![Entity frequency bar chart](docs/screenshots/entity_bar_chart.png)

*Figure 3. Entity and topic frequency, measured in mentions rather than distinct articles.*

![Static tag cloud](docs/screenshots/tag_cloud.png)

*Figure 4. Static tag cloud; larger words represent more mentions.*

![Animated tag cloud](docs/screenshots/animated_tag_cloud.png)

*Figure 5. Animated tag cloud. Use Play or the slider to explore periods. Word size represents mentions; colour represents changes in mentions per 100 articles. New entries and dropped-out terms are shown separately.*

![WordStream](docs/screenshots/wordstream.png)

*Figure 6. WordStream. In the illustrated view, bands represent seven-day rolling mention totals; thicker bands indicate more mentions.*

### Keyword-based topic analysis

Enter a keyword under **Topic evolution over time** to view matching article counts, source counts, the share of selected articles and publication-date trends by source.

![Topic evolution](docs/screenshots/topic_evolution.png)

*Figure 7. Example keyword search for “nvidia”: 220 matching articles across seven sources, representing 6.6% of the selected dataset.*

Automatically extracted entities may contain noisy or imperfect labels. The visualizations describe the collected dataset, not all published news.

## 6. Languages, technologies and libraries

| Technology | Version / role |
| --- | --- |
| Python | 3.13; application, scraping and analysis |
| JavaScript, HTML, CSS | Embedded interactive visualizations and styling |
| MongoDB | 8.x; article storage |
| Docker | Database container environment (optional) |
| Google Chrome | Browser-based article collection |
| D3.js | 7.x; interactive temporal visualizations |
| d3-cloud | 1.x; animated tag cloud layout |
| jsDelivr | CDN for D3.js and d3-cloud |
| CSV | Benchmark datasets and results |
| JSON / Extended JSON | Database export and exchange |
| unittest | Python standard-library testing framework |
| MongoDB Database Tools | 100.20.0 in the tested container |

Python dependencies as declared in `requirements.txt`:

| Library | Version | Purpose |
| --- | --- | --- |
| altair | 6.3.0 | Data visualization |
| beautifulsoup4 | 4.15.0 | HTML parsing and extraction |
| feedparser | 6.0.14 | RSS parsing |
| matplotlib | 3.11.2 | Data visualization |
| newspaper4k | 0.9.6 | Article extraction |
| news-please | 1.6.16 | Article extraction |
| pandas | 3.1.1 | Data processing |
| pymongo | 4.19.0 | MongoDB access |
| rapidfuzz | 3.14.6 | Text similarity |
| requests | 2.34.2 | HTTP requests |
| scrapy | 2.19.0 | Web scraping |
| selenium | 4.51.0 | Browser automation |
| spacy | 3.8.18 | Natural language processing |
| streamlit | 1.67.0 | Dashboard interface |
| wordcloud | 1.9.6 | Static tag cloud generation |

Additional model: `en_core_web_sm` (tested version 3.8.0). D3 dependencies are loaded from a CDN and pinned to major versions only.

## 7. RSS feeds

The following nine feeds from seven news sources are configured in `scripts/rss/rss_feeds.csv`. Availability may change over time.

| Source | RSS feed |
| --- | --- |
| BBC World | https://feeds.bbci.co.uk/news/world/rss.xml |
| BBC Technology | https://feeds.bbci.co.uk/news/technology/rss.xml |
| The Guardian World | https://www.theguardian.com/world/rss |
| The Guardian Technology | https://www.theguardian.com/uk/technology/rss |
| Deutsche Welle | https://rss.dw.com/rdf/rss-en-top |
| Euronews | https://www.euronews.com/rss |
| France 24 | https://www.france24.com/en/rss |
| Al Jazeera | https://www.aljazeera.com/xml/rss/all.xml |
| NPR | https://feeds.npr.org/1004/rss.xml |

## 8. Collect new articles (optional)

With MongoDB running, Google Chrome installed and internet access available, run:

```bash
python scripts/rss/read_rss.py
```

This updates the database using the configured RSS feeds. It is not necessary to run this step to explore the supplied snapshot.

## 9. Database export

The supplied snapshot was exported on 10 December 2026 using MongoDB Database Tools. To create a new export on macOS/Linux (choose a different output filename to preserve the supplied snapshot):

```bash
mkdir -p database_export
docker exec news-mongodb mongoexport --db=news_scraping --collection=articles --jsonArray --jsonFormat=canonical > database_export/articles_new.json
```

Canonical Extended JSON preserves BSON type information. The supplied export contains 3,310 documents (approximately 22 MB). A test import into a separate database restored all 3,310 documents with zero import failures; the restored documents matched the originals in a Python comparison. The unique URL index must be recreated separately as described in Section 3.

## 10. Testing

```bash
python -m unittest discover -s tests -v
```

All 32 automated tests passed in the development environment. The database round-trip and dashboard display were also checked in that environment. A fresh installation and the Windows-specific command variants were not independently tested.
