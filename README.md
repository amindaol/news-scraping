# News scraping dashboard

## Prerequisites

- Python 3.13
- Google Chrome for article collection
- MongoDB, installed locally or running in Docker
- Internet access to install dependencies, collect articles, and load D3 in the dashboard

## Installation

Run these commands from the repository root:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

## MongoDB setup

Start MongoDB on `localhost:27017`. For Docker:

```bash
docker run -d --name news-mongodb -p 127.0.0.1:27017:27017 -v news-mongodb-data:/data/db mongo:8.0
```

If the container already exists, run `docker start news-mongodb`.

## Collect articles

```bash
python scripts/rss/read_rss.py
```

## Start the dashboard

```bash
python -m streamlit run dashboard/app.py
```

Open `http://localhost:8501`.

## Run tests

```bash
python -m unittest discover -s tests -v
```
