"""Industry-Based PPI Dashboard."""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import catalog
import config as C
import data_fetcher as F


# ---------------------------------------------------------------------------
# BLS 벌크 데이터 로드 (Table 모드용)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="BLS 벌크 데이터 로딩 중...")
def load_bulk_observations() -> "pd.DataFrame | None":
    """observations.pkl 로드 (전체 PCU 시리즈 월별 데이터).

    파일이 없으면 BLS에서 자동 다운로드 + 빌드 (콜드 스타트 시 5초 정도).
    빌드 실패 시 None 반환.
    """
    if not C.OBSERVATIONS_PATH.exists():
        try:
            with st.spinner("BLS 벌크 관측값이 없음. 자동 다운로드 중 (약 5초)..."):
                import build_observations  # noqa: WPS433
                build_observations.main()
        except Exception as e:
            st.error(f"BLS 벌크 빌드 실패: {e}")
            return None
    try:
        return pd.read_pickle(C.OBSERVATIONS_PATH)
    except Exception as e:
        st.error(f"observations.pkl 로드 실패: {e}")
        return None

st.set_page_config(
    page_title="Industry PPI Monitor",
    page_icon="📊",
    layout="wide",
)


# ---------------------------------------------------------------------------
# 데이터 로드 (캐시)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=C.CACHE_TTL_OBSERVATIONS, show_spinner=False)
def fetch_obs(series_id: str, start_date: str | None) -> pd.DataFrame:
    obs = F.series_observations(series_id, start_date=start_date)
    if not obs:
        return pd.DataFrame(columns=["date", "value"])
    df = pd.DataFrame(obs)
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"])[["date", "value"]].reset_index(drop=True)
    return df


def transform(df: pd.DataFrame, mode: str) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    if mode == "Level":
        df["plot"] = df["value"]
    elif mode == "YoY %":
        df["plot"] = df["value"].pct_change(12) * 100
    elif mode == "MoM %":
        df["plot"] = df["value"].pct_change(1) * 100
    elif mode == "Indexed (=100)":
        base = df["value"].iloc[0]
        df["plot"] = df["value"] / base * 100 if base else df["value"]
    else:
        df["plot"] = df["value"]
    return df


# ---------------------------------------------------------------------------
# 레이블 포맷 (제목 (코드) 형식, FRED 접두사 제거)
# ---------------------------------------------------------------------------
def clean_title(title: str) -> str:
    """FRED PPI 시리즈 제목의 반복 접두사 제거."""
    prefixes = [
        "Producer Price Index by Industry: ",
        "Producer Price Index by Industry:",
        "PPI by Industry: ",
    ]
    for p in prefixes:
        if title.startswith(p):
            return title[len(p):]
    return title


def format_label(sid: str, max_len: int = 999) -> str:
    """'제목 (코드)' 형식. max_len 넘으면 제목만 자름."""
    meta = catalog.series_by_id().get(sid, {})
    title = clean_title(meta.get("title", ""))
    if not title:
        return sid
    if max_len < 999 and len(title) > max_len:
        title = title[:max_len - 1] + "…"
    return f"{title} ({sid})"


# ---------------------------------------------------------------------------
# 기간 → start_date
# ---------------------------------------------------------------------------
PERIOD_DAYS = {"1Y": 365, "3Y": 365 * 3, "5Y": 365 * 5, "10Y": 365 * 10, "20Y": 365 * 20}


def period_start(period: str, plot_mode: str) -> str | None:
    if period == "MAX":
        return None
    days = PERIOD_DAYS[period]
    if plot_mode == "YoY %":
        days += 400
    return (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# 카탈로그 가용성 체크
# ---------------------------------------------------------------------------
try:
    _cat = catalog.load()
except FileNotFoundError as e:
    st.error(str(e))
    st.code("cd ppi-monitor\npython build_catalog.py", language="bash")
    st.stop()

st.title("📊 Industry-Based PPI Monitor")
st.caption(
    f"FRED Producer Price Index by Industry · 카탈로그 {len(_cat['series']):,}개 시리즈 · "
    f"빌드 {_cat['built_at']}"
)

# ---------------------------------------------------------------------------
# 사이드바: 모드 + 공통 옵션
# ---------------------------------------------------------------------------
with st.sidebar:
    view_mode = st.radio(
        "보기 모드",
        ["Overview (그리드)", "Detail (개별 비교)", "Table (스캐너)"],
        help=(
            "Overview: 섹터 내 여러 시리즈를 작은 차트로 한눈에. "
            "Detail: 1~8개 시리즈 큰 차트로 비교. "
            "Table: 전체 시리즈를 월별 raw + YoY/MoM 테이블로 스캔."
        ),
    )

    # ── 데이터 관리 ────────────────────────────────────────────────
    with st.expander("🗄️ BLS 벌크 데이터"):
        if C.OBSERVATIONS_PATH.exists():
            from datetime import datetime as _dt

            mtime = _dt.fromtimestamp(C.OBSERVATIONS_PATH.stat().st_mtime)
            age_days = (_dt.now() - mtime).days
            size_mb = C.OBSERVATIONS_PATH.stat().st_size / 1024 / 1024
            color = "#2ca02c" if age_days < 35 else "#ff7f0e" if age_days < 60 else "#d62728"
            st.markdown(
                f"파일 크기: {size_mb:.1f} MB  \n"
                f"마지막 갱신: <span style='color:{color};font-weight:600'>"
                f"{age_days}일 전</span> ({mtime.strftime('%Y-%m-%d')})",
                unsafe_allow_html=True,
            )
        else:
            st.caption("⚠️ 벌크 데이터 없음 — 갱신 버튼 누르면 자동 다운로드")

        if st.button("🔄 지금 갱신 (BLS 다운로드, ~5초)"):
            try:
                import build_observations

                with st.spinner("BLS 벌크 다운로드 중..."):
                    build_observations.main()
                load_bulk_observations.clear()
                st.success("✅ 갱신 완료")
                st.rerun()
            except Exception as e:
                st.error(f"갱신 실패: {e}")

        st.caption("BLS PPI는 매월 둘째 주 발표 — 월 1회 갱신 권장")

    st.divider()
    if not view_mode.startswith("Table"):
        st.subheader("표시 옵션")
        period = st.selectbox("기간", ["1Y", "3Y", "5Y", "10Y", "20Y", "MAX"], index=2)
        plot_mode = st.selectbox(
            "그래프 모드", ["Level", "YoY %", "MoM %", "Indexed (=100)"]
        )
        st.divider()
    else:
        period = "1Y"  # 사용 안 됨
        plot_mode = "Level"


# ===========================================================================
# Overview 모드 — 섹터 내 YoY/MoM 상위 N개 미니차트 (BLS 벌크 사용)
# ===========================================================================
PERIOD_MONTHS_MAP = {"1Y": 12, "3Y": 36, "5Y": 60, "10Y": 120, "20Y": 240}


def render_mini_from_bulk(
    sid: str,
    series: "pd.Series",
    sb: dict,
    plot_mode: str,
    chart_cutoff: "pd.Timestamp | None",
    rank_value: float,
    rank_kind: str,
) -> None:
    """BLS 벌크에서 가져온 시리즈 한 줄을 미니차트로."""
    s = series.dropna().sort_index()
    if s.empty:
        return

    meta = sb.get(sid, {})
    title_full = clean_title(meta.get("title", sid))
    title_short = title_full if len(title_full) <= 55 else title_full[:54] + "…"

    # 표시 변환
    if plot_mode == "YoY %":
        plot_y = s.pct_change(12) * 100
    elif plot_mode == "MoM %":
        plot_y = s.pct_change(1) * 100
    elif plot_mode == "Indexed (=100)":
        s_period = s[s.index >= chart_cutoff] if chart_cutoff is not None else s
        base = s_period.iloc[0] if not s_period.empty else None
        plot_y = s / base * 100 if base else s
    else:  # Level
        plot_y = s

    # 기간 슬라이스
    if chart_cutoff is not None:
        plot_y = plot_y[plot_y.index >= chart_cutoff]
    plot_y = plot_y.dropna()

    if plot_y.empty:
        st.caption(f"**{title_short}** — 데이터 부족")
        return

    # 헤더: 제목 + 코드 + 랭킹 메트릭
    rank_label = (
        f"YoY {rank_value:+.1f}%" if rank_kind == "yoy" else f"MoM {rank_value:+.1f}%"
    )
    rank_color = "#d62728" if rank_value > 0 else "#2ca02c"
    st.markdown(
        f"**{title_short}**  \n"
        f"<span style='color:#888;font-size:0.75em'>{sid}</span> · "
        f"<span style='color:{rank_color};font-weight:600;font-size:0.85em'>{rank_label}</span>",
        unsafe_allow_html=True,
    )

    fig = go.Figure(
        go.Scatter(
            x=plot_y.index,
            y=plot_y.values,
            mode="lines",
            line=dict(width=1.5, color="#1f77b4"),
            hovertemplate="%{x|%Y-%m}<br>%{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        height=130,
        margin=dict(l=4, r=4, t=4, b=4),
        showlegend=False,
        xaxis=dict(showgrid=False, tickfont=dict(size=8)),
        yaxis=dict(tickfont=dict(size=8), nticks=4),
        hovermode="x",
    )
    if plot_mode in {"YoY %", "MoM %"}:
        fig.add_hline(y=0, line_color="rgba(128,128,128,0.5)", line_width=0.5)
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False},
        key=f"mini_{rank_kind}_{sid}",
    )

    # 통계 한 줄
    latest_val = s.iloc[-1]
    yoy_val = (
        (s.iloc[-1] - s.iloc[-13]) / s.iloc[-13] * 100 if len(s) >= 13 else None
    )
    yoy_str = ""
    if yoy_val is not None and rank_kind != "yoy":
        c = "#d62728" if yoy_val > 0 else "#2ca02c"
        yoy_str = f" · YoY <span style='color:{c};font-weight:600'>{yoy_val:+.1f}%</span>"
    st.markdown(
        f"<span style='font-size:0.85em'>최신 {latest_val:.1f}{yoy_str} · "
        f"{s.index[-1].strftime('%Y-%m')}</span>",
        unsafe_allow_html=True,
    )


def render_overview_grid(
    ranked: "pd.Series",
    pivot: "pd.DataFrame",
    sb: dict,
    cols_per_row: int,
    plot_mode: str,
    chart_cutoff: "pd.Timestamp | None",
    rank_kind: str,
) -> None:
    ids = ranked.index.tolist()
    for i in range(0, len(ids), cols_per_row):
        row_ids = ids[i:i + cols_per_row]
        cols = st.columns(cols_per_row)
        for j, sid in enumerate(row_ids):
            with cols[j]:
                render_mini_from_bulk(
                    sid, pivot.loc[sid], sb, plot_mode, chart_cutoff,
                    float(ranked.loc[sid]), rank_kind,
                )


def show_overview() -> None:
    bulk = load_bulk_observations()
    if bulk is None:
        st.error("벌크 관측값 데이터가 없어. 먼저 `python build_observations.py` 실행해줘.")
        st.code("cd ppi-monitor\npython build_observations.py", language="bash")
        return

    with st.sidebar:
        sectors = catalog.top_level_sectors()
        sector = st.selectbox(
            "섹터",
            options=sectors,
            format_func=lambda c: f"{c['name']} ({len(catalog.series_in(c['id']))})",
            key="ov_sector",
        )
        series_in_sector = catalog.series_in(sector["id"])

        filt = st.text_input(
            "필터 (제목/ID에서 검색)",
            placeholder="예: steel, cement, gasoline",
            key=f"ov_filt_{sector['id']}",
        )
        if filt:
            q = filt.lower()
            series_in_sector = [
                s for s in series_in_sector
                if q in s["title"].lower() or q in s["id"].lower()
            ]

        st.caption(f"카탈로그 매칭: {len(series_in_sector):,}개")

        top_n = st.slider("YoY / MoM 상위 N개", 4, 24, 12)
        cols_per_row = st.select_slider("열 개수", options=[2, 3, 4], value=4)
        show_yoy = st.checkbox("YoY 상승률 상위 표시", value=True)
        show_mom = st.checkbox("MoM 상승률 상위 표시", value=True)

    sector_ids = {s["id"] for s in series_in_sector}
    sub = bulk[bulk["series_id"].isin(sector_ids)]
    if sub.empty:
        st.info(
            "BLS 벌크 데이터에 매칭되는 시리즈 없음. (가공 시리즈만 있는 섹터는 Detail 모드에서 조회)"
        )
        return

    # 전체 기간 피벗
    pivot = sub.pivot_table(
        index="series_id", columns="date", values="value", aggfunc="last"
    ).sort_index(axis=1)
    if pivot.shape[1] < 13:
        st.info("YoY 계산을 위한 데이터 부족 (최소 13개월 필요).")
        return

    # YoY / MoM 계산 (최신 데이터 기준)
    latest = pivot.iloc[:, -1]
    prev = pivot.iloc[:, -2]
    prev12 = pivot.iloc[:, -13]
    yoy = ((latest - prev12) / prev12 * 100).dropna()
    mom = ((latest - prev) / prev * 100).dropna()

    max_date = pivot.columns[-1]

    # 기간 슬라이스용 cutoff
    chart_cutoff = None
    if period != "MAX":
        chart_cutoff = max_date - pd.DateOffset(months=PERIOD_MONTHS_MAP[period])

    sb = catalog.series_by_id()

    st.markdown(f"## {sector['name']}")
    st.caption(
        f"최신 데이터 기준일 {max_date.strftime('%Y-%m')} · "
        f"카탈로그 {len(sector_ids):,} → BLS 매칭 {pivot.shape[0]:,} · "
        f"YoY 계산 가능 {len(yoy):,} · MoM 계산 가능 {len(mom):,}"
    )

    if show_yoy:
        top_yoy = yoy.sort_values(ascending=False).head(top_n)
        st.markdown(f"### 🔥 YoY 상승률 상위 {len(top_yoy)}")
        st.caption(f"{prev12.name.strftime('%Y-%m')} → {max_date.strftime('%Y-%m')} 변화율 기준")
        render_overview_grid(
            top_yoy, pivot, sb, cols_per_row, plot_mode, chart_cutoff, "yoy"
        )

    if show_mom:
        top_mom = mom.sort_values(ascending=False).head(top_n)
        st.markdown(f"### ⚡ MoM 상승률 상위 {len(top_mom)}")
        st.caption(f"{prev.name.strftime('%Y-%m')} → {max_date.strftime('%Y-%m')} 변화율 기준")
        render_overview_grid(
            top_mom, pivot, sb, cols_per_row, plot_mode, chart_cutoff, "mom"
        )

    if not show_yoy and not show_mom:
        st.info("사이드바에서 YoY 또는 MoM 표시를 켜줘.")


# ===========================================================================
# Detail 모드 — 1~8개 시리즈 큰 차트
# ===========================================================================
def show_detail() -> None:
    with st.sidebar:
        nav_mode = st.radio("탐색 방식", ["트리 탐색", "텍스트 검색"], horizontal=True)
        selected_series_ids: list[str] = []

        if nav_mode == "트리 탐색":
            sectors = catalog.top_level_sectors()
            sector = st.selectbox(
                "1. NAICS 섹터",
                options=sectors,
                format_func=lambda c: f"{c['name']} ({len(catalog.series_in(c['id']))})",
            )
            series_here = catalog.series_in(sector["id"])
            filt = st.text_input(
                "2. 필터",
                placeholder="예: steel, cement",
                key=f"dt_filt_{sector['id']}",
            )
            if filt:
                q = filt.lower()
                series_here = [
                    s for s in series_here
                    if q in s["title"].lower() or q in s["id"].lower()
                ]
                st.caption(f"필터 후 {len(series_here)}개")

            selected_series_ids = st.multiselect(
                "3. 차트에 그릴 시리즈 (최대 8개)",
                options=[s["id"] for s in series_here[:500]],
                format_func=lambda sid: format_label(sid, max_len=70),
                max_selections=8,
            )
            if len(series_here) > 500:
                st.caption("⚠️ 상위 500개만 보임 — 필터를 더 좁혀줘")
        else:
            q = st.text_input("키워드", placeholder="예: steel mill, gasoline")
            if q:
                hits = catalog.search(q)
                st.write(f"검색 결과: **{len(hits)}개**")
                selected_series_ids = st.multiselect(
                    "차트에 그릴 시리즈",
                    options=[s["id"] for s in hits],
                    format_func=lambda sid: format_label(sid, max_len=70),
                    max_selections=8,
                )

    if not selected_series_ids:
        st.info("← 사이드바에서 시리즈를 골라봐. 최대 8개까지 한 차트에 비교 가능.")
        return

    start_date = period_start(period, plot_mode)
    sb = catalog.series_by_id()
    fig = go.Figure()
    stat_rows: list[dict] = []

    for sid in selected_series_ids:
        meta = sb.get(sid, {})
        with st.spinner(f"불러오는 중: {sid}"):
            df = fetch_obs(sid, start_date)
        df = transform(df, plot_mode)
        if df.empty:
            st.warning(f"{format_label(sid)}: 데이터 없음")
            continue

        if plot_mode == "YoY %" and period != "MAX":
            cutoff = pd.Timestamp(datetime.utcnow() - timedelta(days=PERIOD_DAYS[period]))
            df_plot = df[df["date"] >= cutoff]
        else:
            df_plot = df

        title_short = clean_title(meta.get("title", sid))
        if len(title_short) > 40:
            title_short = title_short[:39] + "…"

        fig.add_trace(
            go.Scatter(
                x=df_plot["date"],
                y=df_plot["plot"],
                mode="lines",
                name=f"{title_short} ({sid})",
                hovertemplate=f"<b>{clean_title(meta.get('title', sid))}</b><br>"
                              f"%{{x|%Y-%m}}<br>%{{y:.2f}}<extra></extra>",
            )
        )

        latest = df["value"].iloc[-1]
        yoy = df["value"].pct_change(12).iloc[-1] * 100 if len(df) >= 13 else None
        mom = df["value"].pct_change(1).iloc[-1] * 100 if len(df) >= 2 else None
        stat_rows.append(
            {
                "Title": clean_title(meta.get("title", "")),
                "Code": sid,
                "Latest": round(latest, 2),
                "Date": df["date"].iloc[-1].strftime("%Y-%m"),
                "YoY %": round(yoy, 2) if yoy is not None else None,
                "MoM %": round(mom, 2) if mom is not None else None,
                "Frequency": meta.get("frequency", ""),
            }
        )

    y_label = {
        "Level": "Index (basis varies)",
        "YoY %": "전년 동월 대비 %",
        "MoM %": "전월 대비 %",
        "Indexed (=100)": "기간 시작 = 100",
    }[plot_mode]

    fig.update_layout(
        height=560,
        xaxis_title="",
        yaxis_title=y_label,
        legend=dict(orientation="h", y=-0.18),
        margin=dict(l=10, r=10, t=10, b=10),
        hovermode="x unified",
    )
    if plot_mode in {"YoY %", "MoM %"}:
        fig.add_hline(y=0, line_color="rgba(128,128,128,0.5)", line_width=1)

    st.plotly_chart(fig, use_container_width=True)

    if stat_rows:
        st.subheader("📋 시리즈 요약")
        st.dataframe(pd.DataFrame(stat_rows), use_container_width=True, hide_index=True)

    with st.expander("🔍 선택된 시리즈 상세"):
        for sid in selected_series_ids:
            meta = sb.get(sid, {})
            st.markdown(
                f"**{clean_title(meta.get('title', ''))}** `({sid})`  \n"
                f"기간: {meta.get('observation_start', '')} ~ {meta.get('observation_end', '')} · "
                f"빈도: {meta.get('frequency', '')} · 단위: {meta.get('units_short', '')} · "
                f"계절조정: {meta.get('seasonal_adjustment_short', '')} · "
                f"업데이트: {meta.get('last_updated', '')}  \n"
                f"[FRED에서 보기](https://fred.stlouisfed.org/series/{sid})"
            )


# ===========================================================================
# Table 모드 — 전체 시리즈 스캐너 (월별 raw + YoY/MoM)
# ===========================================================================
def show_table() -> None:
    bulk = load_bulk_observations()
    if bulk is None:
        st.error("벌크 관측값 데이터가 없어. 먼저 `python build_observations.py` 실행해줘.")
        st.code("cd ppi-monitor\npython build_observations.py", language="bash")
        st.caption("BLS pc.data.0.Current 한 번 받아서 data/observations.pkl로 저장 (수 초 소요).")
        return

    with st.sidebar:
        sectors = catalog.top_level_sectors()
        sector = st.selectbox(
            "섹터",
            options=sectors,
            format_func=lambda c: f"{c['name']} ({len(catalog.series_in(c['id']))})",
            key="tb_sector",
        )
        series_in_sector = catalog.series_in(sector["id"])

        filt = st.text_input(
            "필터 (제목/ID)",
            placeholder="예: steel, cement, gasoline",
            key=f"tb_filt_{sector['id']}",
        )
        if filt:
            q = filt.lower()
            series_in_sector = [
                s for s in series_in_sector
                if q in s["title"].lower() or q in s["id"].lower()
            ]

        st.caption(f"카탈로그 매칭: {len(series_in_sector):,}개")

        months_shown = st.slider("월별 컬럼 수", 6, 36, 12)
        sort_by = st.selectbox(
            "정렬",
            [
                "YoY % 내림차순",
                "YoY % 오름차순",
                "MoM % 내림차순",
                "MoM % 오름차순",
                "최신값 내림차순",
                "이름순",
            ],
        )
        table_height = st.slider(
            "테이블 높이 (px)",
            min_value=500,
            max_value=3000,
            value=1200,
            step=100,
            help=(
                "크게 할수록 한 번에 보이는 행 수 증가. "
                "내부 스크롤로 가상화되어 큰 섹터에서도 빠름. "
                "전체 행 한 번에 보려면 우상단 ⋯ → CSV 다운로드 후 엑셀로."
            ),
        )


    if not series_in_sector:
        st.info("조건에 맞는 시리즈 없음. 필터를 풀어보거나 다른 섹터 선택해줘.")
        return

    # 카탈로그의 시리즈 ID와 벌크 데이터 교집합
    sector_ids = {s["id"] for s in series_in_sector}
    catalog_count = len(sector_ids)  # 필터 후 카탈로그 시리즈 수
    sub = bulk[bulk["series_id"].isin(sector_ids)]
    bls_matched_count = sub["series_id"].nunique()  # BLS 벌크에 데이터 있는 수

    if sub.empty:
        st.warning(
            f"이 섹터({sector['name']})의 시리즈 {len(sector_ids):,}개 중 BLS 벌크 데이터에 "
            f"매칭되는 건 0개야. (FRED 가공 시리즈일 수 있음 — Detail 모드에서 개별 조회)"
        )
        return

    # 최신 N개월 (벌크 데이터 기준)
    max_date = sub["date"].max()
    # months_shown + 13 (YoY 계산용)
    cutoff = max_date - pd.DateOffset(months=months_shown + 12)
    sub = sub[sub["date"] >= cutoff]

    # series_id × date 와이드 피벗
    pivot = sub.pivot_table(
        index="series_id", columns="date", values="value", aggfunc="last"
    ).sort_index(axis=1)

    if pivot.empty:
        st.info("표시할 데이터 없음.")
        return

    # 최신값/YoY/MoM 계산
    latest_col = pivot.columns[-1]
    latest = pivot[latest_col]

    mom = None
    if pivot.shape[1] >= 2:
        prev = pivot.iloc[:, -2]
        mom = (latest - prev) / prev * 100

    yoy = None
    if pivot.shape[1] >= 13:
        prev12 = pivot.iloc[:, -13]
        yoy = (latest - prev12) / prev12 * 100

    # 최근 months_shown 개월만 표시 (월 컬럼)
    recent_cols = list(pivot.columns[-months_shown:])
    pivot_display = pivot[recent_cols]
    # 헤더를 'YYYY-MM' 문자열로
    pivot_display = pivot_display.rename(
        columns={c: c.strftime("%Y-%m") for c in recent_cols}
    )
    # 최신 → 과거 순
    pivot_display = pivot_display[list(pivot_display.columns)[::-1]]

    # 메타 (Title, Code) 결합
    sb = catalog.series_by_id()

    def title_of(sid: str) -> str:
        return clean_title(sb.get(sid, {}).get("title", sid))

    out = pd.DataFrame(
        {
            "Title": [title_of(sid) for sid in pivot.index],
            "Code": pivot.index.tolist(),
            "Latest": latest.round(2).values,
            "YoY %": (yoy.round(2).values if yoy is not None else [None] * len(pivot)),
            "MoM %": (mom.round(2).values if mom is not None else [None] * len(pivot)),
        }
    )
    monthly_df = pivot_display.round(2).reset_index(drop=True)
    df_table = pd.concat([out, monthly_df], axis=1)

    # 정렬
    sort_map = {
        "YoY % 내림차순": ("YoY %", False),
        "YoY % 오름차순": ("YoY %", True),
        "MoM % 내림차순": ("MoM %", False),
        "MoM % 오름차순": ("MoM %", True),
        "최신값 내림차순": ("Latest", False),
        "이름순": ("Title", True),
    }
    sort_col, asc = sort_map[sort_by]
    df_table = df_table.sort_values(
        sort_col, ascending=asc, na_position="last"
    ).reset_index(drop=True)

    st.markdown(f"### {sector['name']} 스캐너")
    st.caption(
        f"**{len(df_table):,}개 시리즈 표시** · 최신 데이터 기준일: "
        f"{max_date.strftime('%Y-%m')} · 정렬: {sort_by}"
    )
    drop_bls = catalog_count - bls_matched_count
    drop_window = bls_matched_count - len(df_table)
    st.caption(
        f"📉 시리즈 흐름: 카탈로그 **{catalog_count:,}** → BLS 매칭 **{bls_matched_count:,}** "
        f"(−{drop_bls:,}, FRED 가공 시리즈) → 최근 {months_shown}+12개월 활성 **{len(df_table):,}** "
        f"(−{drop_window:,}, 단종/공백). 가공 시리즈는 Detail 모드에서 조회 가능."
    )

    # CSV 다운로드 (utf-8-sig: Excel에서 한글 깨짐 방지)
    safe_sector = (
        sector["name"].replace(" ", "_").replace(",", "").replace("/", "-")
    )
    filename = (
        f"ppi_{safe_sector}_{max_date.strftime('%Y%m')}_"
        f"{datetime.utcnow().strftime('%Y%m%d')}.csv"
    )
    st.download_button(
        label=f"📥 CSV 다운로드 ({len(df_table):,}행 · 필터·정렬 반영)",
        data=df_table.to_csv(index=False).encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
    )

    st.dataframe(
        df_table,
        use_container_width=True,
        hide_index=True,
        height=min(60 + 35 * len(df_table), table_height),
    )

    st.caption("💡 컬럼 헤더 클릭으로 정렬. 다운로드한 CSV는 현재 필터·정렬 상태 그대로 반영됨.")


# ---------------------------------------------------------------------------
# 라우팅
# ---------------------------------------------------------------------------
if view_mode.startswith("Table"):
    show_table()
elif view_mode.startswith("Overview"):
    show_overview()
else:
    show_detail()
