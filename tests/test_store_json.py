import json
import os

from tool_call_cache.store import Entry, JsonFileStore


def test_json_store_persists_to_disk(tmp_path):
    path = str(tmp_path / "cache.json")
    s = JsonFileStore(path=path, max_entries=5)
    s.put("k", Entry(value={"a": 1}, expires_at=None, tool_name="t"))
    # File exists and contains the entry.
    assert os.path.exists(path)
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    assert "k" in raw and raw["k"]["value"] == {"a": 1}


def test_json_store_reloads_from_disk(tmp_path):
    path = str(tmp_path / "cache.json")
    s = JsonFileStore(path=path, max_entries=5)
    s.put("k", Entry(value=42, expires_at=None, tool_name="t"))
    # New store instance loads the same file.
    s2 = JsonFileStore(path=path, max_entries=5)
    e = s2.get("k")
    assert e is not None and e.value == 42


def test_json_store_handles_corrupt_file(tmp_path):
    path = str(tmp_path / "cache.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{not-json")
    s = JsonFileStore(path=path, max_entries=5)
    # Should not raise; behaves like an empty store.
    assert s.get("any") is None


def test_json_store_evict_persists(tmp_path):
    path = str(tmp_path / "cache.json")
    s = JsonFileStore(path=path, max_entries=5)
    s.put("k", Entry(value=1, expires_at=None, tool_name="t"))
    assert s.evict("k") is True
    s2 = JsonFileStore(path=path, max_entries=5)
    assert s2.get("k") is None
