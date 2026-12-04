# News scraping dashboard performance

The original dashboard fetched article text from MongoDB and ran spaCy when an entity view missed its Streamlit cache. On 2,645 articles, entity extraction and aggregation took 93.681 seconds, and preparing the animated tag cloud took 95.754 seconds. The animation repeated the same extraction logic per publication day. MongoDB fetching and Python filters accounted for a small fraction of that time.

## Architecture

- **Shared extraction.** `entity_extraction.py` lazily loads `en_core_web_sm` and the existing case-insensitive `PhraseMatcher`. It emits `PERSON`, `ORG`, `GPE`, and predefined topic mentions in order, preserving repeated occurrences. It also constructs and validates versioned records.
- **RSS ingestion.** `scripts/rss/read_rss.py` uses the shared extractor after URL deduplication and the video and empty-text checks. The existing `$setOnInsert` upsert stores the article and its mentions together. If extraction fails, the script logs the error and saves the article without an extraction record.
- **Dashboard.** `dashboard/database.py` fetches the stored mentions alongside the URL, publication date, and text. `dashboard/analysis.py` aggregates mentions for the current selection and preserves ordering, counts, surname merging, and daily animation aggregation. Article text still supports keyword search. `dashboard/app.py` calls both aggregation functions directly after the source and date filters.

Each article in `news_scraping.articles` can contain this field alongside its existing fields:

```json
{
  "entity_extraction": {
    "version": 1,
    "mentions": [
      {"text": "Paris", "label": "GPE"},
      {"text": "climate change", "label": "TOPIC"}
    ]
  }
}
```

An empty `mentions` list is a valid successful extraction. For missing, invalid, or outdated records with usable text, the dashboard batches fallback extraction and combines the results in the original article order. If a batch fails, it keeps the results already received and retries the remaining articles individually. Articles that still fail are omitted from entity counts, and the dashboard warns how many were omitted. Keyword search and unrelated charts continue working. Fully stored selections make zero spaCy calls. Fallback work can recur on dashboard reruns, especially after an extraction version change.

## Backfill

`scripts/rss/backfill_entities.py` defaults to a read-only dry run and supports `--batch-size`, `--limit`, and explicit `--apply`. It batches extraction from existing article text and updates only `entity_extraction` when the text and prior extraction record still match what it read. Completed records serve as checkpoints. Failures remain eligible for retry, and newer-version records are skipped.

- The snapshotted 25-article pilot updated all 25 in **1.866 s**, with zero skips or failures. Stored mentions matched runtime extraction exactly. A second pass over those IDs made zero extraction calls and zero writes.
- The full run used batch size 100 and updated the remaining **2,620** articles in **98.950 s** (**99.996 s** including snapshot and verification). It skipped the 25 completed pilot records and had zero failures or other skips.
- The full BSON snapshot comparison confirmed unchanged article text and metadata, unchanged pilot records, and no added, deleted, or duplicate articles. Final coverage was **2,645 of 2,645 (100%)**, with zero eligible articles in the final dry run.

## Benchmark results

Times are wall-clock seconds. The original columns are repeat medians for uncached extraction and aggregation via the original dashboard wrappers. The final columns are medians of seven direct calls using stored mentions.

| Backend operation | Original | Final | Speedup |
|---|---:|---:|---:|
| Entity results, 2,645 articles | 93.681 | 0.0325 | ~2,882× |
| Animated tag cloud data, 2,645 articles | 95.754 | 0.0531 | ~1,803× |
| Entity results, 432 articles | 18.440 | 0.0058 | ~3,162× |
| Animated tag cloud data, 432 articles | 18.519 | 0.0084 | ~2,215× |

After backfill, the Streamlit wrappers still hashed the full article payload on each call. Cache-hit medians were **0.641–0.645 s** for all articles and **0.127–0.128 s** for 432 articles. Removing both wrappers made direct execution **12–22× faster** than those cache hits.

The separate post-backfill benchmark measured a repeat fetch with a fresh MongoDB client at **0.0988 s**, up from **0.0513 s** before adding stored mentions to the projection. Source filtering took about **0.0059 s** for all articles and **0.0016 s** for the seven-day selection, and the date filter took about **0.00032 s**. Cold dashboard module import fell from **1.096 s** to **0.667 s** in fresh Python processes. These are separate backend measurements. Total dashboard loading time, browser rendering, and animation playback were outside the benchmark.

### Method and verification

The benchmark used the existing local MongoDB collection. The smaller selection was reconstructed from the original counts and source filters: 750 articles in the seven-day window, narrowed to 432 from Al Jazeera, DW, France 24, and The Guardian. The baseline did not record individual IDs for that selection. Timings are local observations and depend on article volume, hardware, and cache state.

One legacy run per selection and visualization path confirmed exact ordered entity results and identical animation frames. The final timing runs used only stored mentions and verified zero spaCy calls. All **18 automated tests** passed, covering extraction, RSS ingestion, stored-record validation, fallback failure isolation, and backfill safety. A Streamlit smoke test with an in-memory fixture confirmed that all three entity views warn when extraction fails and that keyword search and source and date filters still work.

## What’s making headlines?

The animated cloud shows the 25 most-mentioned people, places, organisations and topics in a seven-day period. Bigger words had more mentions. The side lists show words that entered or dropped out of the top 25 compared with the previous period. Words that drop out may still be mentioned in the news.

The date and source filters choose which articles count. Each timeline step moves the displayed seven-day period forward by one calendar day, including periods with no articles or with articles but no mentions to show. The animation labels both cases separately.

Word size, ranking and side-list membership use raw mention counts. Colour compares mentions per 100 articles with the previous period. Green means getting more attention, red means getting less attention, and grey means **stable attention**, a relative change of 5% or less in either direction. A rise from zero is an increase when both periods have articles. If either period has no articles, there is no rate comparison. Hovering over or focusing a word shows the raw counts and rates for the available periods. Rounded rates are marked “about.”

The current suite has **25 passing tests**, including the exact threshold boundaries, zero rates and empty periods. Browser checks at 1,140 px and 390 px confirmed that the timeline retained every calendar day and that all 25 words fit in each populated period of the all-sources dataset.
