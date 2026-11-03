
import csv
from pathlib import Path

HTML_RESULTS = Path("results/html")
EVALUATION_RESULTS = Path("results/evaluation")

HTML_RESULTS.mkdir(parents=True, exist_ok=True)
EVALUATION_RESULTS.mkdir(parents=True, exist_ok=True)

METHODS = [
    "beautifulsoup",
    "newspaper",
    "newsplease",
    "scrapy",
    "selenium_chrome",
    "selenium_firefox",
]


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


# Load article IDs from the annotated dataset.
articles = read_csv(Path("data/input/test_articles.csv"))
article_ids = [row["id"] for row in articles]

# Load HTML measurements.
html_lengths = {}

for method in METHODS:
    path = HTML_RESULTS / f"{method}_html.csv"
    for row in read_csv(path):
        html_lengths[(row["article_id"], method)] = int(row["html_length"])

# Load extraction evaluation.
evaluation = {
    (row["article_id"], row["method"]): row
    for row in read_csv(EVALUATION_RESULTS / "evaluation.csv")
}

# 1. HTML comparison: one row per article.
comparison_rows = []

for article_id in article_ids:
    row = {"article_id": article_id}
    for method in METHODS:
        row[method] = html_lengths.get((article_id, method), "")
    comparison_rows.append(row)

write_csv(
    HTML_RESULTS / "html_comparison.csv",
    ["article_id"] + METHODS,
    comparison_rows,
)

# 2. Retrieval vs extraction: one row per article and method.
status_rows = []

for article_id in article_ids:
    for method in METHODS:
        html_length = html_lengths.get((article_id, method))
        result = evaluation.get((article_id, method))

        status_rows.append({
            "article_id": article_id,
            "method": method,
            "html_retrieved": html_length is not None,
            "html_length": html_length if html_length is not None else "",
            "extraction_success": (
                result["status"].strip().lower() == "extracted"
                if result else False
            ),
        })

write_csv(
    HTML_RESULTS / "retrieval_extraction.csv",
    [
        "article_id",
        "method",
        "html_retrieved",
        "html_length",
        "extraction_success",
    ],
    status_rows,
)

print("Created results/html_comparison.csv")
print("Created results/retrieval_extraction.csv")

# Print a short summary.
print("\nMethod                 HTML retrieved   Extraction successful")
for method in METHODS:
    rows = [r for r in status_rows if r["method"] == method]
    retrieved = sum(r["html_retrieved"] for r in rows)
    extracted = sum(r["extraction_success"] for r in rows)
    print(f"{method:<22} {retrieved:>3}/{len(rows)}          {extracted:>3}/{len(rows)}")
