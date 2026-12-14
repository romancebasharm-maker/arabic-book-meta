import json

from arabic_book_meta import JsonCache


def test_roundtrip(tmp_path):
    cache = JsonCache(tmp_path / "cache.json")
    cache.set("openlibrary:9789770930847", {"found": True, "record": {"title": "السكرية"}})
    assert cache.get("openlibrary:9789770930847")["record"]["title"] == "السكرية"
    assert cache.get("missing") is None
    assert len(cache) == 1


def test_persisted_to_disk_and_reloadable(tmp_path):
    path = tmp_path / "cache.json"
    JsonCache(path).set("k", {"found": True})
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["entries"]["k"]["value"] == {"found": True}
    assert JsonCache(path).get("k") == {"found": True}


def test_expiry_uses_ttl(tmp_path):
    now = [1000.0]
    cache = JsonCache(tmp_path / "c.json", ttl=10, clock=lambda: now[0])
    cache.set("k", {"found": True})
    now[0] += 9
    assert cache.get("k") is not None
    now[0] += 2
    assert cache.get("k") is None


def test_misses_expire_faster_than_hits(tmp_path):
    now = [1000.0]
    cache = JsonCache(tmp_path / "c.json", ttl=1000, miss_ttl=10, clock=lambda: now[0])
    cache.set("miss", None)
    now[0] += 11
    assert cache.get("miss") is None
    assert "miss" not in cache


def test_disabled_cache_never_writes(tmp_path):
    path = tmp_path / "cache.json"
    cache = JsonCache(path, enabled=False)
    cache.set("k", {"found": True})
    assert not path.exists()
    assert cache.get("k") is None


def test_clear_and_delete(tmp_path):
    cache = JsonCache(tmp_path / "c.json")
    cache.set("a", {"found": True})
    cache.set("b", {"found": True})
    cache.delete("a")
    assert cache.get("a") is None
    cache.clear()
    assert len(cache) == 0


def test_max_entries_drops_oldest(tmp_path):
    now = [1000.0]
    cache = JsonCache(tmp_path / "c.json", max_entries=2, clock=lambda: now[0])
    for i in range(4):
        now[0] += 1
        cache.set(f"k{i}", {"found": True})
    assert len(cache) <= 2
    assert cache.get("k3") is not None
