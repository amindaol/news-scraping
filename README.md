# News scraping dashboard

## Set up

Install Python 3.13, Chrome, and MongoDB. Install Firefox too if you plan to run the scraper comparison. Chrome and Firefox use Selenium's browser-driver management. The machine needs internet access to install dependencies, fetch feeds and articles, and load the dashboard's D3 scripts.

Clone the repository and run the following commands from its root:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

Start MongoDB on `localhost:27017`. For example, with Docker running:

```bash
docker run -d --name news-mongodb -p 127.0.0.1:27017:27017 -v news-mongodb-data:/data/db mongo:8.0
```

If you already created that container, run `docker start news-mongodb`. The scraper will create the `news_scraping.articles` collection when it first stores articles.

## Collect articles and open the dashboard

```bash
python scripts/rss/read_rss.py
python -m streamlit run dashboard/app.py
```

Open `http://localhost:8501`. Edit `scripts/rss/rss_feeds.csv` to change the feeds.

### Schedule RSS collection on macOS (optional)

Create the `logs` directory and save the following as `~/Library/LaunchAgents/com.news-scraping.rss.plist`. Replace every `/absolute/path/to/news-scraping` with the full path to your checkout.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.news-scraping.rss</string>
  <key>ProgramArguments</key>
  <array>
    <string>/absolute/path/to/news-scraping/.venv/bin/python</string>
    <string>/absolute/path/to/news-scraping/scripts/rss/read_rss.py</string>
  </array>
  <key>WorkingDirectory</key><string>/absolute/path/to/news-scraping</string>
  <key>StandardOutPath</key><string>/absolute/path/to/news-scraping/logs/rss.log</string>
  <key>StandardErrorPath</key><string>/absolute/path/to/news-scraping/logs/rss-error.log</string>
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>9</integer><key>Minute</key><integer>0</integer></dict>
    <dict><key>Hour</key><integer>21</integer><key>Minute</key><integer>0</integer></dict>
  </array>
</dict>
</plist>
```

```bash
mkdir -p logs
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.news-scraping.rss.plist"
```

Choose times when the Mac is awake, online, and MongoDB is running.

## Backfill an existing database

Preview which articles need extraction before applying the backfill. Back up the database before applying changes.

```bash
python scripts/rss/backfill_entities.py --dry-run --batch-size 100
python scripts/rss/backfill_entities.py --apply --batch-size 100
```

If the backfill is interrupted, rerun the apply command. Completed records are skipped.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Run the scraper comparison

The comparison uses `data/input/test_articles.csv`. To regenerate the reports from the checked-in extraction results, run:

```bash
python scripts/analysis/evaluate.py
python scripts/analysis/analyze_html.py
python scripts/analysis/create_distance_table.py
```

To collect fresh comparison results, run the extractors before those three commands. This fetches live articles and replaces the working comparison outputs. Use a separate checkout if you need to keep those outputs as-is.

```bash
python scrapers/beautifulsoup_scraper.py
python scrapers/newspaper_scraper.py
python scrapers/newsplease_scraper.py
python scrapers/scrapy_scraper.py
python scrapers/selenium_combinations.py
```
