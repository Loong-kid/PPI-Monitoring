"""PPI 모니터 — 상수 및 경로."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _resolve_fred_key() -> str:
    """FRED_API_KEY 로드: 1) env (.env or OS), 2) Streamlit secrets fallback."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        return key
    # Streamlit Cloud 배포 환경에서는 st.secrets로 들어옴
    try:
        import streamlit as st  # noqa: WPS433 (런타임 import 의도적)

        return str(st.secrets.get("FRED_API_KEY", "")).strip()
    except Exception:
        return ""


FRED_API_KEY = _resolve_fred_key()

BASE_URL = "https://api.stlouisfed.org/fred"

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

CATALOG_PATH = DATA_DIR / "catalog.json"
OBS_CACHE_DIR = DATA_DIR / "observations_cache"
OBS_CACHE_DIR.mkdir(exist_ok=True)

# BLS 벌크 데이터 (Table 모드용 — 전체 시리즈 즉시 로드)
BLS_BULK_URL = "https://download.bls.gov/pub/time.series/pc/pc.data.0.Current"
BLS_USER_AGENT = "wkorotk@gmail.com"  # BLS 요구사항: 식별 가능한 UA
OBSERVATIONS_PATH = DATA_DIR / "observations.pkl"

INDUSTRY_BASED_CATEGORY_ID = 33584
PPI_RELEASE_ID = 46

REQUEST_TIMEOUT = 30
RATE_LIMIT_SLEEP = 0.6
MAX_RETRIES = 3

CACHE_TTL_OBSERVATIONS = 60 * 60 * 6
