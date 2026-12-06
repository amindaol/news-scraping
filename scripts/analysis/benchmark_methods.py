# Define the scraper method names used in the comparison reports.

DIRECT_METHODS = ["beautifulsoup", "newspaper", "newsplease", "scrapy"]
METHODS = DIRECT_METHODS + [
    f"selenium_{browser}_{method}"
    for method in DIRECT_METHODS
    for browser in ("chrome", "firefox")
]
