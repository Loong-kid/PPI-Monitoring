"""카탈로그 로드 및 탐색 유틸."""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import config as C


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    if not C.CATALOG_PATH.exists():
        raise FileNotFoundError(
            f"카탈로그가 없어. 먼저 `python build_catalog.py` 실행해줘.\n"
            f"기대 경로: {C.CATALOG_PATH}"
        )
    with C.CATALOG_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def categories_by_id() -> dict[int, dict]:
    return {c["id"]: c for c in load()["categories"]}


def series_list() -> list[dict]:
    return load()["series"]


def series_by_id() -> dict[str, dict]:
    return {s["id"]: s for s in series_list()}


def top_level_sectors() -> list[dict]:
    """Industry Based 바로 아래 19개 NAICS 섹터."""
    root = load()["root_category_id"]
    return sorted(
        [c for c in load()["categories"] if c["parent_id"] == root],
        key=lambda c: c["name"],
    )


def children_of(category_id: int) -> list[dict]:
    return sorted(
        [c for c in load()["categories"] if c["parent_id"] == category_id],
        key=lambda c: c["name"],
    )


def series_in(category_id: int) -> list[dict]:
    return sorted(
        [s for s in series_list() if category_id in s["category_ids"]],
        key=lambda s: (-s.get("popularity", 0), s["title"]),
    )


def search(query: str, limit: int = 200) -> list[dict]:
    q = query.strip().lower()
    if not q:
        return []
    hits = []
    for s in series_list():
        hay = f"{s['id']} {s['title']}".lower()
        if all(token in hay for token in q.split()):
            hits.append(s)
    hits.sort(key=lambda s: (-s.get("popularity", 0), s["title"]))
    return hits[:limit]


def path_of(category_id: int) -> list[str]:
    cats = categories_by_id()
    cat = cats.get(category_id)
    if not cat:
        return []
    return cat["path"]
