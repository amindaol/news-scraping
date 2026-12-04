from pymongo import MongoClient

MONGO_URI = "mongodb://localhost:27017/"
DATABASE_NAME = "news_scraping"
COLLECTION_NAME = "articles"


def get_collection():
    """Connect to the MongoDB articles collection."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return client[DATABASE_NAME][COLLECTION_NAME]


def get_total_articles():
    """Return the total number of stored articles."""
    collection = get_collection()
    return collection.count_documents({})

def get_articles():
    """Return article data needed for dashboard analysis."""
    collection = get_collection()

    return list(
        collection.find(
            {},
            {
                "_id": 0,
                "url": 1,
                "publication_date": 1,
                "text": 1,
                "entity_extraction": 1,
            },
        )
    )

