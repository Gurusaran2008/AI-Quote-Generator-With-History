import requests

SOURCES = [
    ("dummyjson", "https://dummyjson.com/quotes/random",
     lambda d: (d.get("quote"), d.get("author"))),
    ("zenquotes", "https://zenquotes.io/api/random",
     lambda d: (d[0].get("q"), d[0].get("a"))),
]

def fetch_random_quote(timeout=5):
    """Try each public API in turn; return a validated dict or None."""
    for name, url, parse in SOURCES:
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            text, author = parse(r.json())
            text = (text or "").strip()
            if not text:
                continue
            return {"quote_text": text, "author": (author or "").strip() or "Unknown",
                    "category": None, "source_api": name}
        except (requests.RequestException, ValueError, KeyError, IndexError,
                TypeError, AttributeError):
            continue
    return None
