"""BLS PPI Industry 벌크 데이터 다운로더.

BLS의 pc.data.0.Current (~60MB TSV) 한 번에 받아서
모든 PCU 시리즈 월별 관측값을 data/observations.pkl에 저장.

FRED API로 시리즈당 1번씩 호출(4,200+개 = 40분+)하는 대신
이 파일 하나로 즉시 전체 데이터 확보.

사용:
    python build_observations.py

권장 갱신 주기: 월 1회 (BLS PPI는 매월 둘째 주 발표)
"""
from __future__ import annotations

import io
import sys
import time

import pandas as pd
import requests

import config as C


def normalize_series_id(bls_id: str) -> str:
    """BLS 'PCU1133--1133--' → FRED 'PCU11331133'."""
    return bls_id.strip().replace("-", "")


def period_to_month(period: str) -> int | None:
    """'M01' → 1, 'M13' (연간 평균) → None."""
    if period.startswith("M") and period[1:].isdigit():
        m = int(period[1:])
        if 1 <= m <= 12:
            return m
    return None


def main() -> None:
    print(f"[1/4] BLS 벌크 파일 다운로드: {C.BLS_BULK_URL}")
    started = time.time()
    headers = {"User-Agent": C.BLS_USER_AGENT}
    resp = requests.get(C.BLS_BULK_URL, headers=headers, timeout=120, stream=True)
    resp.raise_for_status()
    raw = resp.content
    print(f"  → {len(raw) / 1024 / 1024:.1f} MB 받음 ({time.time() - started:.1f}초)")

    print("[2/4] TSV 파싱 중...")
    parse_start = time.time()
    df = pd.read_csv(
        io.BytesIO(raw),
        sep="\t",
        dtype={"series_id": str, "year": int, "period": str, "value": str},
        skipinitialspace=True,
    )
    # 컬럼명 공백 제거
    df.columns = [c.strip() for c in df.columns]
    # 문자열 컬럼 공백 제거
    df["series_id"] = df["series_id"].str.strip()
    df["period"] = df["period"].str.strip()
    # 숫자 변환
    df["value"] = pd.to_numeric(df["value"].str.strip(), errors="coerce")
    print(f"  → {len(df):,} 행 파싱 ({time.time() - parse_start:.1f}초)")

    print("[3/4] FRED 포맷 매핑 + 월별 필터링 중...")
    transform_start = time.time()
    df["month"] = df["period"].map(period_to_month)
    df = df.dropna(subset=["month", "value"])
    df["month"] = df["month"].astype(int)
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01"
    )
    df["fred_id"] = df["series_id"].map(normalize_series_id)
    df = df[["fred_id", "date", "value"]].rename(columns={"fred_id": "series_id"})
    df = df.sort_values(["series_id", "date"]).reset_index(drop=True)
    print(
        f"  → {df['series_id'].nunique():,}개 시리즈, "
        f"{len(df):,} 관측값 ({time.time() - transform_start:.1f}초)"
    )

    print(f"[4/4] 저장 중: {C.OBSERVATIONS_PATH}")
    save_start = time.time()
    df.to_pickle(C.OBSERVATIONS_PATH)
    size_mb = C.OBSERVATIONS_PATH.stat().st_size / 1024 / 1024
    print(f"  → {size_mb:.1f} MB ({time.time() - save_start:.1f}초)")

    total = time.time() - started
    print(f"\n완료 ({total:.1f}초 소요)")
    print(f"날짜 범위: {df['date'].min().strftime('%Y-%m')} ~ {df['date'].max().strftime('%Y-%m')}")


if __name__ == "__main__":
    try:
        main()
    except requests.HTTPError as e:
        print(f"ERROR: BLS 다운로드 실패 — {e}", file=sys.stderr)
        print(f"  URL: {C.BLS_BULK_URL}", file=sys.stderr)
        print(f"  User-Agent: {C.BLS_USER_AGENT}", file=sys.stderr)
        sys.exit(1)
