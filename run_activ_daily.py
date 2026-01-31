#!/usr/bin/env python3
"""
공휴일·주말 제외 매일 자동 실행용 진입점.
오늘이 영업일(평일 + 비공휴일)일 때만 액티브 ETF 구성종목 조회 후 DB 적재를 실행합니다.
Windows 작업 스케줄러 등에서 이 스크립트를 매일 호출하도록 설정하세요.
"""
import sys
from datetime import date

# 주말(토·일) 제외
def is_weekend(d: date) -> bool:
    return d.weekday() >= 5  # 5=토, 6=일


def is_holiday_today() -> bool:
    """한국 공휴일 여부 (holidays 패키지, 주말 제외)."""
    try:
        import holidays
        kr = holidays.SouthKorea(years=[date.today().year])
        return date.today() in kr
    except Exception:
        return False


def main() -> int:
    today = date.today()
    if is_weekend(today):
        print(f"[{today}] 주말이라 실행하지 않습니다.", file=sys.stderr)
        return 0
    if is_holiday_today():
        print(f"[{today}] 공휴일이라 실행하지 않습니다.", file=sys.stderr)
        return 0

    # 영업일이면 액티브 ETF 구성종목 조회 → DB 적재 (CSV 미생성)
    from src.main import main as main_cli
    argv = [
        "--all", "--market", "E",
        "--activ-constituents", "--load-db", "--no-csv",
    ]
    return main_cli(argv)


if __name__ == "__main__":
    sys.exit(main())
