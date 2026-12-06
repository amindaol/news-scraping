# Read dashboard articles from MongoDB.

from pymongo import MongoClient

from mongo_settings import COLLECTION_NAME, DATABASE_NAME, MONGO_URI


def get_collection():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return client[DATABASE_NAME][COLLECTION_NAME]


def get_articles():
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
