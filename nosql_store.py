"""
NoSQL (document) store for flexible, schema-less data:
  * chat_messages   - every user / bot utterance with raw emotion scores
  * activity_log    - free-form behavioural events (page views, sessions, context)

If the environment variable MONGO_URI is set and `pymongo` is installed,
MongoDB is used. Otherwise a small embedded JSON document store is used so the
project runs with zero setup. Both expose the same interface.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


def _matches(doc: dict, flt: dict) -> bool:
    """Tiny subset of Mongo query semantics: equality, $in, $gte, $lte."""
    for key, cond in flt.items():
        val = doc.get(key)
        if isinstance(cond, dict):
            for op, arg in cond.items():
                if op == "$in" and val not in arg:
                    return False
                if op == "$gte" and (val is None or val < arg):
                    return False
                if op == "$lte" and (val is None or val > arg):
                    return False
                if op == "$ne" and val == arg:
                    return False
        elif val != cond:
            return False
    return True


class JsonDocStore:
    """Embedded document store: one JSON-lines file per collection."""

    backend = "Embedded JSON document store"

    def __init__(self, folder: str | Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, collection: str) -> Path:
        return self.folder / f"{collection}.jsonl"

    def _load(self, collection: str) -> list[dict]:
        p = self._path(collection)
        if not p.exists():
            return []
        with p.open(encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def insert(self, collection: str, doc: dict) -> str:
        doc = dict(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        doc.setdefault("ts", datetime.now().isoformat(timespec="seconds"))
        with self._lock, self._path(collection).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
        return doc["_id"]

    def find(self, collection: str, flt: dict | None = None, sort: str | None = "ts",
             descending: bool = False, limit: int | None = None) -> list[dict]:
        with self._lock:
            docs = [d for d in self._load(collection) if _matches(d, flt or {})]
        if sort:
            docs.sort(key=lambda d: d.get(sort) or "", reverse=descending)
        return docs[:limit] if limit else docs

    def update(self, collection: str, doc_id: str, changes: dict) -> None:
        with self._lock:
            docs = self._load(collection)
            for d in docs:
                if d["_id"] == doc_id:
                    d.update(changes)
            with self._path(collection).open("w", encoding="utf-8") as fh:
                for d in docs:
                    fh.write(json.dumps(d, ensure_ascii=False) + "\n")

    def count(self, collection: str, flt: dict | None = None) -> int:
        return len(self.find(collection, flt, sort=None))

    def delete_many(self, collection: str, flt: dict) -> None:
        with self._lock:
            docs = [d for d in self._load(collection) if not _matches(d, flt)]
            with self._path(collection).open("w", encoding="utf-8") as fh:
                for d in docs:
                    fh.write(json.dumps(d, ensure_ascii=False) + "\n")


class MongoDocStore:
    """Same interface, backed by MongoDB."""

    backend = "MongoDB"

    def __init__(self, uri: str, db_name: str = "moodloop"):
        from pymongo import MongoClient  # imported lazily
        self.db = MongoClient(uri, serverSelectionTimeoutMS=3000)[db_name]
        self.db.command("ping")
        self.db.chat_messages.create_index([("user_id", 1), ("ts", 1)])
        self.db.activity_log.create_index([("user_id", 1), ("ts", 1)])

    def insert(self, collection: str, doc: dict) -> str:
        doc = dict(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        doc.setdefault("ts", datetime.now().isoformat(timespec="seconds"))
        self.db[collection].insert_one(doc)
        return doc["_id"]

    def find(self, collection: str, flt: dict | None = None, sort: str | None = "ts",
             descending: bool = False, limit: int | None = None) -> list[dict]:
        cur = self.db[collection].find(flt or {})
        if sort:
            cur = cur.sort(sort, -1 if descending else 1)
        if limit:
            cur = cur.limit(limit)
        return list(cur)

    def update(self, collection: str, doc_id: str, changes: dict) -> None:
        self.db[collection].update_one({"_id": doc_id}, {"$set": changes})

    def count(self, collection: str, flt: dict | None = None) -> int:
        return self.db[collection].count_documents(flt or {})

    def delete_many(self, collection: str, flt: dict) -> None:
        self.db[collection].delete_many(flt)


def get_doc_store(data_dir: str | Path) -> Any:
    uri = os.environ.get("MONGO_URI")
    if uri:
        try:
            return MongoDocStore(uri)
        except Exception as exc:  # fall back silently but visibly in the UI
            print(f"[MoodLoop] MongoDB unavailable ({exc}); using embedded store.")
    return JsonDocStore(Path(data_dir) / "nosql")
