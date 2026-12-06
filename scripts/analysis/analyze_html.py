# Compare HTML retrieval and extraction outcomes.

import csv
from pathlib import Path

from benchmark_methods import DIRECT_METHODS, METHODS

HTML_RESULTS = Path("results/html")
EVALUATION_RESULTS = Path("results/evaluation")
SELENIUM_RESULTS = Path("results/selenium_combinations_all_four.csv")

HTML_RESULTS.mkdir(parents=True, exist_ok=True)
EVALUATION_RESULTS.mkdir(parents=True, exist_ok=True)

def read_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


articles = read_csv(Path("data/input/test_articles.csv"))
article_ids = [row["id"] for row in articles]

html_lengths = {}

for method in DIRECT_METHODS:
    path = HTML_RESULTS / f"{method}_html.csv"
    for row in read_csv(path):
        html_lengths[(row["article_id"], method)] = int(row["html_length"])

for row in read_csv(SELENIUM_RESULTS):
    if row["html_length"]:
        html_lengths[(row["article_id"], row["method"])] = int(row["html_length"])

evaluation = {
    (row["article_id"], row["method"]): row
    for row in read_csv(EVALUATION_RESULTS / "evaluation.csv")
}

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

print(f"Created {HTML_RESULTS / 'html_comparison.csv'}")
print(f"Created {HTML_RESULTS / 'retrieval_extraction.csv'}")

print("\nMethod                 HTML retrieved   Extraction successful")
for method in METHODS:
    rows = [r for r in status_rows if r["method"] == method]
    retrieved = sum(r["html_retrieved"] for r in rows)
    extracted = sum(r["extraction_success"] for r in rows)
    print(f"{method:<22} {retrieved:>3}/{len(rows)}          {extracted:>3}/{len(rows)}")
