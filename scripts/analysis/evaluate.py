
import csv
import re
from pathlib import Path
from difflib import SequenceMatcher
from rapidfuzz.distance import Levenshtein

# Files and folders
test_file = Path("data/input/test_articles.csv")
extracted_file = Path("data/extracted/extracted_articles.csv")
selenium_file = Path("results/selenium_combinations_all_four.csv")
results_dir = Path("results/evaluation")
results_dir.mkdir(exist_ok=True)

methods = [
    "beautifulsoup",
    "newspaper",
    "newsplease",
    "scrapy",
    "selenium_chrome_beautifulsoup",
    "selenium_firefox_beautifulsoup",
    "selenium_chrome_newspaper",
    "selenium_firefox_newspaper",
    "selenium_chrome_newsplease",
    "selenium_firefox_newsplease",
    "selenium_chrome_scrapy",
    "selenium_firefox_scrapy",
]

def normalize(text):
    # Remove differences in whitespace
    return re.sub(r"\s+", " ", text).strip()


# Read manually annotated articles from CSV
with test_file.open("r", encoding="utf-8", newline="") as file:
    articles = list(csv.DictReader(file))

extractions = {}

for input_file in [extracted_file, selenium_file]:
    with input_file.open("r", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = (int(row["article_id"]), row["method"])
            extractions[key] = row["text"]

results = []

for article in articles:
    article_id = int(article["id"])
    article_url = article["url"]
    truth = normalize(article["ground_truth"])

    for method in methods:
        extracted = normalize(
            extractions.get((article_id, method), "")
        )   

        if extracted:
            status = "extracted"

            # Actual edit distance (number of character edits)
            levenshtein_distance = Levenshtein.distance(
                truth, extracted
            )

            # Normalized similarity: 0 to 1
            levenshtein_similarity = round(
                Levenshtein.normalized_similarity(
                    truth, extracted
                ),
                4
            )

            sequence_similarity = round(
                SequenceMatcher(
                    None, truth, extracted, autojunk=False
                ).ratio(),
                4
            )
        else:
            status = "failed"
            levenshtein_distance = ""
            levenshtein_similarity = ""
            sequence_similarity = ""

        results.append({
            "article_id": article_id,
            "article_url": article_url,
            "method": method,
            "status": status,
            "levenshtein_distance": levenshtein_distance,
            "levenshtein_similarity": levenshtein_similarity,
            "sequence_matcher_similarity": sequence_similarity,
            "ground_truth_words": len(truth.split()),
            "extracted_words": len(extracted.split()),
        })


# Save detailed results
output_file = results_dir / "evaluation.csv"

with output_file.open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file, fieldnames=results[0].keys()
    )
    writer.writeheader()
    writer.writerows(results)

print(f"Saved results to {output_file}")

# Print summary
print("\nEVALUATION SUMMARY")
print("-" * 95)

for method in methods:
    method_results = [
        r for r in results if r["method"] == method
    ]

    successful = [
        r for r in method_results
        if r["status"] == "extracted"
    ]

    success_rate = (
        len(successful) / len(method_results)
        if method_results else 0
    )

    avg_lev = (
        sum(
            r["levenshtein_similarity"]
            for r in successful
        ) / len(successful)
        if successful else 0
    )

    avg_seq = (
        sum(r["sequence_matcher_similarity"] for r in successful)
        / len(successful)
        if successful else 0
    )

    print(
        f"{method:17} "
        f"Extraction rate: {success_rate:.0%}  "
        f"Lev: {avg_lev:.3f}  "
        f"Seq: {avg_seq:.3f}"
    )
    
