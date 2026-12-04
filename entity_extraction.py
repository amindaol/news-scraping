"""Extract ordered entity and topic mentions from article text."""

from functools import lru_cache
from itertools import chain

EXTRACTION_VERSION = 1
ENTITY_TYPES = {"PERSON", "ORG", "GPE"}

TOPIC_PHRASES = [
    "climate change",
    "global warming",
    "artificial intelligence",
    "machine learning",
    "inflation",
    "interest rates",
    "stock market",
    "economic growth",
    "renewable energy",
    "immigration",
    "unemployment",
    "trade war",
    "human rights",
]


@lru_cache(maxsize=1)
def _load_pipeline():
    import spacy
    from spacy.matcher import PhraseMatcher

    model = spacy.load("en_core_web_sm")
    matcher = PhraseMatcher(model.vocab, attr="LOWER")
    matcher.add("TOPICS", [model.make_doc(phrase) for phrase in TOPIC_PHRASES])
    return model, matcher


def extract_mentions(texts):
    """Yield one ordered list of (text, label) mentions per input text."""
    texts = iter(texts)
    first_text = next(texts, None)
    if first_text is None:
        return

    model, matcher = _load_pipeline()
    for doc in model.pipe(chain((first_text,), texts), batch_size=20):
        mentions = []
        for entity in doc.ents:
            name = entity.text.strip()
            if entity.label_ in ENTITY_TYPES and len(name) >= 3:
                mentions.append((name, entity.label_))

        for _, start, end in matcher(doc):
            mentions.append((doc[start:end].text.lower(), "TOPIC"))

        yield mentions


def read_stored_mentions(extraction):
    """Return ordered mentions for a valid current record, or None."""
    if not isinstance(extraction, dict):
        return None

    version = extraction.get("version")
    if (
        not isinstance(version, int)
        or isinstance(version, bool)
        or version != EXTRACTION_VERSION
    ):
        return None

    mentions = extraction.get("mentions")
    if not isinstance(mentions, list):
        return None

    result = []
    for mention in mentions:
        if not isinstance(mention, dict):
            return None
        name = mention.get("text")
        label = mention.get("label")
        if not isinstance(name, str) or not isinstance(label, str):
            return None
        if label == "TOPIC":
            if name not in TOPIC_PHRASES:
                return None
        elif label not in ENTITY_TYPES or len(name) < 3 or name != name.strip():
            return None
        result.append((name, label))
    return result


def make_extraction_record(mentions):
    return {
        "version": EXTRACTION_VERSION,
        "mentions": [{"text": name, "label": label} for name, label in mentions],
    }
