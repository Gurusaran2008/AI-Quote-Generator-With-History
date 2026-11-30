import requests
from services import quote_service as qs

class R:
    def __init__(s, j): s.j = j
    def raise_for_status(s): pass
    def json(s): return s.j

def test_missing_author_becomes_unknown(monkeypatch):
    monkeypatch.setattr(qs.requests, "get", lambda u, timeout: R({"quote": "Hi", "author": ""}))
    assert qs.fetch_random_quote()["author"] == "Unknown"

def test_timeout_and_invalid_response_return_none(monkeypatch):
    def boom(u, timeout): raise requests.Timeout()
    monkeypatch.setattr(qs.requests, "get", boom)
    assert qs.fetch_random_quote() is None
    monkeypatch.setattr(qs.requests, "get", lambda u, timeout: R({"nope": 1}))
    assert qs.fetch_random_quote() is None
