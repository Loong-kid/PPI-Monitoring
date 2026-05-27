"""Industry-Based PPI 카탈로그 빌더.

FRED Category 33584(Industry Based) 아래의 모든 카테고리와 시리즈를
재귀적으로 수집해서 data/catalog.json에 저장한다.

처음 실행 시 수 분 소요. 재실행은 점진 업데이트(기존 카탈로그 보존).
사용:
    python build_catalog.py
"""
from __future__ import annotations

import json
import sys
import time
from typing import Any

import config as C
import data_fetcher as F


def walk(category_id: int, path: list[str], categories: dict, series: dict) -> None:
    children = F.category_children(category_id)
    for child in children:
        cid = child["id"]
        name = child["name"]
        child_path = path + [name]
        categories[cid] = {
            "id": cid,
            "name": name,
            "parent_id": category_id,
            "path": child_path,
        }
        print(f"  [{cid}] {' > '.join(child_path)}", flush=True)
        # 해당 카테고리의 시리즈
        for s in F.category_series(cid):
            sid = s["id"]
            if sid not in series:
                series[sid] = {
                    "id": sid,
                    "title": s.get("title", ""),
                    "frequency": s.get("frequency_short", ""),
                    "units_short": s.get("units_short", ""),
                    "seasonal_adjustment_short": s.get("seasonal_adjustment_short", ""),
                    "observation_start": s.get("observation_start", ""),
                    "observation_end": s.get("observation_end", ""),
                    "last_updated": s.get("last_updated", ""),
                    "popularity": s.get("popularity", 0),
                    "category_ids": [cid],
                }
            else:
                if cid not in series[sid]["category_ids"]:
                    series[sid]["category_ids"].append(cid)
        # 재귀
        walk(cid, child_path, categories, series)


def main() -> None:
    if not C.FRED_API_KEY:
        print("ERROR: FRED_API_KEY가 비어있어 (.env 확인)", file=sys.stderr)
        sys.exit(1)

    started = time.time()
    print(f"Industry-Based PPI 카탈로그 빌드 시작 (root category {C.INDUSTRY_BASED_CATEGORY_ID})")

    categories: dict[int, dict] = {
        C.INDUSTRY_BASED_CATEGORY_ID: {
            "id": C.INDUSTRY_BASED_CATEGORY_ID,
            "name": "Industry Based",
            "parent_id": None,
            "path": ["Industry Based"],
        }
    }
    series: dict[str, dict] = {}

    walk(C.INDUSTRY_BASED_CATEGORY_ID, ["Industry Based"], categories, series)

    elapsed = time.time() - started
    catalog: dict[str, Any] = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_seconds": round(elapsed, 1),
        "root_category_id": C.INDUSTRY_BASED_CATEGORY_ID,
        "categories": list(categories.values()),
        "series": list(series.values()),
    }

    with C.CATALOG_PATH.open("w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    print(
        f"\n완료: 카테고리 {len(categories)}개, 시리즈 {len(series)}개, "
        f"{elapsed:.1f}초 소요 → {C.CATALOG_PATH}"
    )


if __name__ == "__main__":
    main()
