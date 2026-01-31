# SH_INVEST

한국투자증권 Open API를 사용해 **한국 주식 코드·한글명·가격**을 조회하는 파이썬 프로젝트입니다.

## 요구사항

- Python 3.8+
- [한국투자증권 Open API](https://apiportal.koreainvestment.com/) 앱키·앱시크릿

## 설치

```bash
cd SH_INVEST
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

## 설정

`.env.example`을 참고해 프로젝트 루트에 `.env` 파일을 만들고, 앱키·앱시크릿을 넣습니다.

```env
KIS_APPKEY=발급받은_앱키
KIS_APPSECRET=발급받은_앱시크릿
```

## 사용법

### 단일 종목 조회

```bash
python -m src.main --code 005930 --market J
```

- `--market J`: 코스피 (기본)
- `--market Q`: 코스닥

### 시장 전체 종목 조회 (한 CSV로 저장)

코스피 또는 코스닥 **전체** 종목을 한 번에 조회해 하나의 CSV로 저장합니다. (FinanceDataReader로 종목 목록 조회 후, 한국투자 API로 가격·한글명 조회)

```bash
# 코스피 전체 → kospi_all.csv (--csv 생략 시 기본 파일명)
python -m src.main --all --market J --csv kospi_all.csv

# 코스닥 전체 → kosdaq_all.csv
python -m src.main --all --market Q --csv kosdaq_all.csv

# ETF만 별도 조회 → etf_all.csv
python -m src.main --all --market E --csv etf_all.csv
```

- `--all`: 시장 전체 종목 조회
- `--market J`: 코스피, `--market Q`: 코스닥, **`--market E`: ETF만**
- `--csv`: 저장할 CSV 경로 (생략 시 `kospi_all.csv` / `kosdaq_all.csv` / `etf_all.csv`)
- `--include-etf`: **국내 ETF 종목까지 포함** (J 또는 Q 선택 시 코스피/코스닥 종목 + ETF, 중복 제거)
- **`--activ-csv`**: ETF 조회 시 한글명에 **activ** 또는 **액티브**가 포함된 종목만 **별도 CSV**로 저장. 경로 생략 시 메인 CSV 이름에 `_activ` 접미사 (예: `etf_all_activ.csv`). **액티브 CSV 파일명에는 실행일자(YYYYMMDD)가 자동으로 붙습니다** (예: `etf_activ_only_20250130.csv`).

```bash
# ETF 전체 + 액티브 ETF만 별도 파일 (etf_all.csv, etf_all_activ.csv)
python -m src.main --all --market E

# 액티브 ETF 파일 경로 지정
python -m src.main --all --market E --csv etf_all.csv --activ-csv etf_activ_only.csv

# 액티브만 실행: 전체 ETF CSV는 저장하지 않고, 액티브 ETF CSV만 저장 (기본: etf_activ.csv)
python -m src.main --all --market E --activ-only

# 액티브만 + 저장 경로 지정
python -m src.main --all --market E --activ-only --activ-csv etf_activ_only.csv

# 액티브 ETF + 구성종목 별도 CSV (etf_code, etf_name, constituent_code, constituent_name, weight, eval_amt)
python -m src.main --all --market E --activ-constituents
python -m src.main --all --market E --activ-only --activ-constituents --constituents-csv etf_activ_constituents.csv

# 액티브 ETF 구성종목을 MariaDB ksh_stock.ACTIV_ETF 에 적재 (YMD=실행일자 YYYYMMDD)
python -m src.main --all --market E --activ-only --activ-constituents --load-db
```

- **`--activ-constituents`**: 액티브 ETF의 **구성종목**을 별도 CSV로 저장 (한국투자 API ETF 구성종목시세). 파일명에 실행일자(YYYYMMDD) 붙음 (예: `etf_activ_constituents_20250130.csv`).
- **`--constituents-csv`**: 구성종목 CSV 경로 (생략 시 `etf_activ_constituents_YYYYMMDD.csv`).
- **`--load-db`**: 액티브 ETF 구성종목을 **MariaDB** `ksh_stock.ACTIV_ETF` 테이블에 적재. 컬럼: YMD(실행일자 YYYYMMDD), ETF_CODE, ETF_NM, CODE, CODE_NM. `.env`에 `MARIADB_HOST`, `MARIADB_USER`, `MARIADB_PASSWORD`, `MARIADB_DATABASE`(기본 `ksh_stock`) 설정 필요.

```bash
# 코스피 전체 + ETF → 한 CSV
python -m src.main --all --market J --include-etf --csv kospi_etf.csv
```

대량 조회이므로 API 호출 간격(0.15초)이 적용되어 완료까지 시간이 걸릴 수 있습니다.

### 여러 종목 조회 (파일)

종목코드를 한 줄에 하나씩 적은 텍스트 파일을 준비한 뒤:

```bash
python -m src.main --list codes.txt --market J --csv result.csv
```

- `--list codes.txt`: 종목코드 목록 파일
- `--csv result.csv`: 조회 결과를 저장할 CSV 경로

## 출력 예시

```
종목코드	한글명	현재가
005930	삼성전자	71200
000660	SK하이닉스	182500
```

CSV로 저장 시 `code`, `name`, `price`, `market` 컬럼으로 저장됩니다.

## 매일 자동 실행 (공휴일·주말 제외)

주말(토·일)과 한국 공휴일을 제외한 **영업일**에만 액티브 ETF 구성종목을 조회해 DB에 적재하려면 아래를 사용하세요.

### 1. 의존성

```bash
pip install -r requirements.txt
```

`holidays` 패키지로 한국 공휴일을 판별합니다.

### 2. 수동 실행

```bash
cd SH_INVEST
python run_activ_daily.py
```

- 오늘이 **주말**이면 실행하지 않고 종료
- 오늘이 **공휴일**이면 실행하지 않고 종료
- **평일 + 비공휴일**이면 `--all --market E --activ-constituents --load-db --no-csv` 와 동일하게 실행

### 3. Windows 작업 스케줄러로 매일 오전 7시 30분 실행

공휴일·주말을 제외한 **매일 오전 7시 30분**에 자동 실행하려면:

1. **작업 스케줄러** 열기: Win + R → `taskschd.msc` 입력 후 Enter
2. 오른쪽 **「기본 작업 만들기」** 클릭
3. **이름**: 예) `SH_INVEST 액티브ETF DB적재` → 다음
4. **트리거**: 「매일」 → 다음
5. **시작**: 오늘 날짜, **시간: 07:30:00** (오전 7시 30분) → 다음
6. **동작**: 「프로그램 시작」 → 다음
7. **프로그램/스크립트**에 아래 중 하나 입력:
   - **방법 A (배치 파일)**  
     `C:\Users\yikim\PRJ\SH_INVEST\run_activ_daily.bat`
   - **방법 B (Python 직접)**  
     **프로그램**: `C:\Users\yikim\PRJ\SH_INVEST\.venv\Scripts\python.exe`  
     **인수 추가**: `run_activ_daily.py`
8. **시작 위치(선택 사항)** (방법 B일 때 권장):  
   `C:\Users\yikim\PRJ\SH_INVEST`
9. **다음** → **마침**

실제로 실행되는 건 **매일 07:30**이고, `run_activ_daily.py` 안에서 **주말·공휴일이면 아무 작업 없이 종료**합니다.

---

## Git + GitHub 백업

코드를 GitHub에 올려 두면 다른 PC에서도 받을 수 있고, 수정 이력도 보관됩니다. `.env`·`.venv`·생성 CSV는 `.gitignore`에 있어 **업로드되지 않습니다.**

### 1. Git 설치 (아직 없다면)

- Windows: https://git-scm.com/download/win 에서 설치
- 설치 후 터미널에서 `git --version` 으로 확인

### 2. 저장소 초기화 및 첫 커밋

프로젝트 폴더에서:

```bash
cd C:\Users\yikim\PRJ\SH_INVEST

git init
git add .
git status
git commit -m "Initial commit: SH_INVEST 액티브 ETF 구성종목 DB 적재"
```

### 3. GitHub에 새 저장소 만들기

1. https://github.com 로그인
2. 오른쪽 상단 **+** → **New repository**
3. **Repository name**: 예) `SH_INVEST`
4. **Public** 선택, **Create repository** 클릭
5. 생성된 페이지에 나오는 **저장소 URL** 복사 (예: `https://github.com/사용자명/SH_INVEST.git`)

### 4. 원격 연결 후 푸시

```bash
git branch -M main
git remote add origin https://github.com/사용자명/SH_INVEST.git
git push -u origin main
```

- `사용자명`은 본인 GitHub 아이디로 바꾸세요.
- 처음 푸시 시 브라우저나 Git이 로그인을 요청할 수 있습니다.

### 5. 이후 수정 시 백업

코드를 수정한 뒤:

```bash
git add .
git commit -m "변경 내용 요약"
git push
```

**주의**: `.env`는 GitHub에 올라가지 않습니다. 다른 PC에서 클론한 뒤에는 `.env.example`을 참고해 `.env`를 직접 만들어야 합니다.
"# SH_INVEST" 
"# SH_INVEST" 
