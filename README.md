# News Scraping Dashboard

## 1. Prerequisites

- Python 3.13 (tested with Python 3.13.2)
- MongoDB 8, installed locally or running in Docker
- Google Chrome (required for collecting new articles)
- Internet access for installing dependencies, collecting articles and loading interactive visualizations

## 2. Installation

Download and extract the provided ZIP archive. Open a terminal in the project root directory.

Create and activate a virtual environment:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

On Windows, use the following commands in PowerShell instead:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the required Python libraries and the spaCy English language model:

```bash
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

## 3. MongoDB setup

The application requires MongoDB running on `localhost:27017`.

To start MongoDB using Docker:

```bash
docker run -d --name news-mongodb -p 127.0.0.1:27017:27017 -v news-mongodb-data:/data/db mongo:8.0
```

If the container already exists, start it using:

```bash
docker start news-mongodb
```

## 4. Import the provided database

The project includes a database export containing 3,310 news articles, collected from seven news sources.

The export is located at:

`database_export/articles.json`

For a fresh database running in Docker, import the articles using:

```bash
docker cp database_export/articles.json news-mongodb:/tmp/articles.json
docker exec news-mongodb mongoimport --db=news_scraping --collection=articles --file=/tmp/articles.json --jsonArray
```

If MongoDB is installed locally, use MongoDB Database Tools:

```bash
mongoimport --db=news_scraping --collection=articles --file=database_export/articles.json --jsonArray
```

Restore the unique URL index to prevent duplicate articles:

```bash
python -c "from pymongo import MongoClient; MongoClient('mongodb://localhost:27017/')['news_scraping']['articles'].create_index('url', unique=True)"
```

The database export and import were verified successfully, with all 3,310 documents restored and their contents matching the original documents.

## 5. Start the dashboard

Run:

```bash
python -m streamlit run dashboard/app.py
```

Open http://localhost:8501 in a web browser.

Select **All time** and all available news sources to explore the complete imported dataset.

The dashboard provides:

- Time range and news source filtering
- Article distribution by source and publication date
- Entity and topic frequency analysis
- Static and animated tag clouds
- WordStream visualization
- Keyword-based topic analysis

## 6. Collect new articles

To collect additional articles from the configured RSS feeds, run:

```bash
python scripts/rss/read_rss.py
```

Google Chrome and an internet connection are required for article collection.
