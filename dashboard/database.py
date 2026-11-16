from pymongo import MongoClient

MONGO_URI = "mongodb://localhost:27017/"
DATABASE_NAME = "news_scraping"
COLLECTION_NAME = "articles"


def get_collection():
    """Return the MongoDB articles collection."""
    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000,
    )
    return client[DATABASE_NAME][COLLECTION_NAME]


def get_articles():
    """Fetch article data needed for dashboard analysis."""
    collection = get_collection()

    return list(
        collection.find(
            {},
            {
                "_id": 0,
                "url": 1,
                "publication_date": 1,
                "text": 1,
            },
        )
    )
