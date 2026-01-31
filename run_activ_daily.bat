@echo off
REM SH_INVEST 프로젝트 루트에서 실행. 공휴일/주말 제외 시에만 액티브 ETF DB 적재.
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
)
python run_activ_daily.py
REM 작업 스케줄러에서 호출할 때는 pause 제거된 채로 실행됨 (수동 실행 시 pause 필요하면 아래 주석 해제)
REM pause
