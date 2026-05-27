"""FRED API 호출 래퍼 — 재시도 및 레이트 리밋 포함."""
from __future__ import annotations

import time
from typing import Any

import requests

import config as C


class FredError(RuntimeError):
    pass


def _get(endpoint: str, **params: Any) -> dict:
    if not C.FRED_API_KEY:
        raise FredError(".env의 FRED_API_KEY가 비어있어")

    params = {**params, "api_key": C.FRED_API_KEY, "file_type": "json"}
    url = f"{C.BASE_URL}/{endpoint}"

    for attempt in range(C.MAX_RETRIES):
        try:
            resp = requests.get(url, params=params, timeout=C.REQUEST_TIMEOUT)
            if resp.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            time.sleep(C.RATE_LIMIT_SLEEP)
            return resp.json()
        except requests.RequestException as e:
            if attempt == C.MAX_RETRIES - 1:
                raise FredError(f"FRED 호출 실패 {endpoint}: {e}") from e
            time.sleep(2 ** attempt)
    raise FredError("재시도 한도 초과")


def category_children(category_id: int) -> list[dict]:
    data = _get("category/children", category_id=category_id)
    return data.get("categories", [])


def category_series(category_id: int) -> list[dict]:
    results: list[dict] = []
    offset = 0
    while True:
        data = _get("category/series", category_id=category_id, limit=1000, offset=offset)
        batch = data.get("seriess", [])
        results.extend(batch)
        if len(batch) < 1000:
            break
        offset += 1000
    return results


def series_observations(series_id: str, start_date: str | None = None) -> list[dict]:
    params: dict[str, Any] = {"series_id": series_id}
    if start_date:
        params["observation_start"] = start_date
    data = _get("series/observations", **params)
    return data.get("observations", [])


def series_info(series_id: str) -> dict:
    data = _get("series", series_id=series_id)
    seriess = data.get("seriess", [])
    return seriess[0] if seriess else {}
