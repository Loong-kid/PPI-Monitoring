# Industry-Based PPI Monitor

FRED의 **Producer Price Index by Industry** (NAICS 분류, `PCU*` 시리즈 6,000+개) 를 한 화면에서 탐색하는 Streamlit 대시보드.

3가지 보기 모드:
- **Overview**: 섹터 내 시리즈를 작은 차트 그리드로 한눈에
- **Detail**: 1~8개 시리즈 큰 차트로 비교 (FRED API 실시간)
- **Table**: 전체 4,000+ 시리즈 월별 raw + YoY/MoM 컬러 히트맵으로 스캔 (BLS 벌크)

---

## 빠른 시작

처음 실행:

```powershell
cd C:\Users\공도일\Desktop\코딩\ppi-monitor
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# .env 파일에 FRED_API_KEY 채우기 (이미 있음)

# 카탈로그 빌드 (40초~1분 소요, 1회만, FRED 시리즈 메타)
python build_catalog.py

# 벌크 관측값 빌드 (5초 소요, 1회 또는 월 1회 갱신, BLS 50MB 다운로드)
python build_observations.py

# 대시보드 실행
streamlit run app.py
```

이후에는 [dashboard.bat](dashboard.bat) **더블클릭**만 하면 됨. 벌크 데이터가 없으면 자동 빌드 시도.

### 갱신 주기

- `catalog.json` — FRED가 새 시리즈 추가하면 재빌드 (드물게). **Git에 커밋되어 있어 클라우드 배포 시 즉시 사용**
- `observations.pkl` — BLS PPI 매월 둘째 주 발표 → 월 1회 `python build_observations.py`. **gitignored, 클라우드 배포 시 콜드 스타트마다 자동 빌드**

---

## 인터넷 배포 (Streamlit Community Cloud)

### 한 번만 설정

1. https://share.streamlit.io 접속 → GitHub 계정으로 로그인
2. "Create app" → 이 repo 선택, branch=main, main file=`app.py`
3. **Advanced settings → Secrets** 에 아래 붙여넣기:
   ```toml
   FRED_API_KEY = "your_fred_api_key_here"
   ```
4. Deploy 클릭 → 1~2분 후 `https://<your-app-name>.streamlit.app` 주소 생성

### 작동 원리

- GitHub `main` 푸시 → Streamlit Cloud 자동 재배포
- `catalog.json`은 git에 있어 즉시 가용 (3MB)
- `observations.pkl`은 콜드 스타트 시 BLS에서 자동 다운로드 (5초)
- FRED API 키는 Streamlit Cloud의 secrets에서만 노출, repo에는 없음

### 제약

- 무료 티어: **public repo 필수**, 앱 도메인은 `<slug>.streamlit.app`
- 트래픽 없으면 슬립 → 다음 방문자가 ~30초 콜드 스타트 (BLS 다운 포함하면 ~35초)
- 메모리 1GB / 1 CPU — Manufacturing 4,000+ 시리즈 무리없이 처리됨

---

## 데이터 구조

- **루트 카테고리**: 33584 (Industry Based)
- **하위**: 19개 NAICS 섹터 (Manufacturing, Mining, Utilities 등)
- **시리즈 ID 형식**: `PCU + NAICS코드 + 제품코드` (예: `PCU327310327310` = 시멘트 제조업)
- FRED는 NAICS 서브트리를 카테고리로 나누지 않으므로, 섹터 안에서는 **텍스트 필터**로 좁힘

| 섹터 | 시리즈 수 |
|---|---:|
| Manufacturing | 4,206 |
| Retail Trade | 327 |
| Transportation and Warehousing | 245 |
| Information | 227 |
| Health Care and Social Assistance | 211 |
| Wholesale Trade | 201 |
| Mining, Quarrying, and Oil and Gas Extraction | 191 |
| Finance and Insurance | 127 |
| Utilities | 90 |
| ... | ... |

---

## 기능

- **탐색 방식 2종**
  - 트리 탐색: 섹터 → 텍스트 필터 → 시리즈 다중 선택
  - 텍스트 검색: 전체 6,135개 시리즈에서 키워드 검색 (AND 매칭)
- **그래프 모드**: Level / YoY % / MoM % / Indexed (=100)
- **기간 선택**: 1Y / 3Y / 5Y / 10Y / 20Y / MAX
- **다중 시리즈 비교**: 최대 8개 동시 표시
- **요약 통계 테이블**: 최신값, YoY%, MoM%, 빈도

---

## 카탈로그 갱신

FRED가 새 시리즈를 추가하거나 분류가 바뀌면 카탈로그를 다시 빌드해야 함:

```powershell
python build_catalog.py
```

`data/catalog.json` 덮어씀.

---

## 파일

| 파일 | 역할 |
|---|---|
| `app.py` | Streamlit 메인 |
| `data_fetcher.py` | FRED API 래퍼 (재시도/레이트 리밋) |
| `catalog.py` | 카탈로그 로드/검색 유틸 |
| `build_catalog.py` | Industry Based 트리 전체 수집 스크립트 |
| `config.py` | 상수, 경로, API 키 로드 |
| `data/catalog.json` | 카테고리 + 시리즈 메타 (gitignored) |
| `dashboard.bat` | 더블클릭 실행기 |
