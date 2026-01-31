"""CLI: 주식 코드·한글명·가격 조회."""
import argparse
import csv
import os
import sys
from datetime import date
from typing import List

from dotenv import load_dotenv

from .db import load_constituents_to_mariadb, require_db_config
from .etf_constituents import get_activ_etf_constituents
from .kis_auth import get_token, require_env
from .market_codes import get_market_codes
from .stock_info import get_stocks_info, MARKET_ETF, MARKET_KOSDAQ, MARKET_KOSPI


def load_codes_from_file(path: str) -> List[str]:
    """파일에서 6자리 종목코드 목록 읽기 (한 줄에 하나)."""
    codes = []
    if not os.path.exists(path):
        return codes
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            code = line.strip().lstrip("\ufeff")
            if code and len(code) == 6 and code.isdigit():
                codes.append(code)
    return codes


def save_csv(rows: List[dict], path: str) -> None:
    """code, name, price 등으로 CSV 저장."""
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def save_csv_or_fallback(rows: List[dict], path: str) -> str:
    """CSV 저장. PermissionError 시 임시 폴더에 저장하고 실제 저장 경로 반환."""
    try:
        save_csv(rows, path)
        return path
    except PermissionError:
        fallback = os.path.join(os.environ.get("TEMP", "."), os.path.basename(path))
        save_csv(rows, fallback)
        return fallback


def is_activ_name(name: str) -> bool:
    """한글명에 activ(대소문자 무관) 또는 액티브가 포함되어 있으면 True."""
    if not name:
        return False
    return "activ" in name.lower() or "액티브" in name


def filter_activ_rows(rows: List[dict]) -> List[dict]:
    """rows 중 한글명에 activ/액티브가 포함된 행만 반환."""
    return [r for r in rows if is_activ_name(r.get("name") or "")]


def path_with_date(path: str, execution_date: date) -> str:
    """파일 경로의 확장자 앞에 실행일자(YYYYMMDD)를 붙인 경로 반환. 예: etf_activ.csv -> etf_activ_20250130.csv"""
    base, ext = os.path.splitext(path)
    return f"{base}_{execution_date:%Y%m%d}{ext}"


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(
        description="한국투자증권 API로 주식 코드·한글명·가격 조회 (SH_INVEST)"
    )
    parser.add_argument(
        "--code",
        type=str,
        help="단일 종목코드 (6자리)",
    )
    parser.add_argument(
        "--list",
        type=str,
        dest="list_file",
        help="종목코드 목록 파일 경로 (한 줄에 6자리 코드 하나씩)",
    )
    parser.add_argument(
        "--market",
        type=str,
        choices=("J", "Q", "E"),
        default="J",
        help="시장: J=코스피, Q=코스닥, E=ETF만 (기본: J)",
    )
    parser.add_argument(
        "--csv",
        type=str,
        default=None,
        help="결과를 저장할 CSV 파일 경로",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        dest="all_market",
        help="지정 시장(코스피/코스닥/ETF) 전체 종목 조회 후 CSV 저장. --market과 --csv와 함께 사용.",
    )
    parser.add_argument(
        "--include-etf",
        action="store_true",
        dest="include_etf",
        help="--all 사용 시 국내 ETF 종목까지 포함 (코스피/코스닥 종목 + ETF).",
    )
    parser.add_argument(
        "--activ-csv",
        type=str,
        default=None,
        dest="activ_csv",
        help="ETF 조회 시 한글명에 'activ' 또는 '액티브'가 포함된 종목만 저장할 CSV 경로 (--all --market E에서 사용).",
    )
    parser.add_argument(
        "--activ-only",
        action="store_true",
        dest="activ_only",
        help="ETF 조회 시 액티브 ETF CSV만 저장 (전체 ETF CSV는 저장하지 않음). --all --market E와 함께 사용.",
    )
    parser.add_argument(
        "--activ-constituents",
        action="store_true",
        dest="activ_constituents",
        help="액티브 ETF의 구성종목을 별도 CSV로 저장. --all --market E에서 액티브 ETF가 있을 때 사용.",
    )
    parser.add_argument(
        "--constituents-csv",
        type=str,
        default=None,
        dest="constituents_csv",
        help="액티브 ETF 구성종목을 저장할 CSV 경로 (생략 시 etf_activ_constituents_YYYYMMDD.csv).",
    )
    parser.add_argument(
        "--load-db",
        action="store_true",
        dest="load_db",
        help="액티브 ETF 구성종목을 MariaDB ksh_stock.ACTIV_ETF 테이블에 적재. --activ-constituents와 함께 사용.",
    )
    parser.add_argument(
        "--no-csv",
        action="store_true",
        dest="no_csv",
        help="CSV 파일 생성 생략 (액티브 ETF·구성종목 CSV 미저장, DB 적재만 수행 가능).",
    )
    args = parser.parse_args(argv)

    if args.activ_only and (not args.all_market or args.market != MARKET_ETF):
        parser.error("--activ-only는 --all --market E와 함께 사용해야 합니다.")
    if args.load_db and not args.activ_constituents:
        parser.error("--load-db는 --activ-constituents와 함께 사용해야 합니다.")

    if not args.all_market and not args.code and not args.list_file:
        parser.error("--all, --code, --list 중 하나는 필요합니다.")
    if args.all_market and (args.code or args.list_file):
        parser.error("--all 사용 시 --code, --list는 사용할 수 없습니다.")

    load_dotenv()
    appkey = require_env("KIS_APPKEY")
    appsecret = require_env("KIS_APPSECRET")
    token = get_token(appkey, appsecret)

    if args.all_market:
        if args.market == MARKET_ETF:
            market_label = "ETF"
        else:
            market_label = "코스피" if args.market == MARKET_KOSPI else "코스닥"

        if args.market != MARKET_ETF and args.include_etf:
            print(f"{market_label} + ETF 전체 종목코드 조회 중...", file=sys.stderr)
        else:
            print(f"{market_label} 전체 종목코드 조회 중...", file=sys.stderr)
        codes = get_market_codes(args.market, include_etf=args.include_etf)
        if not codes:
            print("시장 종목 목록을 가져오지 못했습니다.", file=sys.stderr)
            return 1
        if args.market == MARKET_ETF:
            if args.activ_only or args.no_csv:
                csv_path = None
            else:
                csv_path = args.csv or "etf_all.csv"
            api_market = MARKET_KOSPI  # 국내 ETF 현재가 API는 코스피(J) 사용
        else:
            csv_path = None if args.no_csv else (args.csv or (
                "kospi_all.csv" if args.market == MARKET_KOSPI else "kosdaq_all.csv"
            ))
            api_market = args.market
        if csv_path:
            print(f"종목 수: {len(codes)}, CSV: {csv_path}", file=sys.stderr)
        else:
            print(f"종목 수: {len(codes)}" + (" (CSV 미저장)" if args.no_csv else " (액티브만 저장)"), file=sys.stderr)
        rows = get_stocks_info(
            token, appkey, appsecret, codes, market=api_market, sleep_sec=0.15
        )
    elif args.code:
        codes = [args.code.strip()]
        csv_path = args.csv
        rows = get_stocks_info(token, appkey, appsecret, codes, market=args.market)
    else:
        codes = load_codes_from_file(args.list_file)
        if not codes:
            print("파일에서 유효한 종목코드를 읽지 못했습니다.", file=sys.stderr)
            return 1
        csv_path = args.csv
        rows = get_stocks_info(token, appkey, appsecret, codes, market=args.market)

    if not rows:
        print("조회 결과가 없습니다.", file=sys.stderr)
        return 1

    # 출력 (전체 조회 시에는 요약만)
    if not args.all_market:
        print("종목코드\t한글명\t현재가")
        for r in rows:
            print(f"{r['code']}\t{r['name']}\t{r['price']}")
    else:
        print(f"조회 완료: {len(rows)}건", file=sys.stderr)

    if csv_path and rows and not args.no_csv:
        save_csv(rows, csv_path)
        print(f"\nCSV 저장: {csv_path}")

    # ETF 조회 시 activ/액티브 포함 종목 처리 (전체 액티브 ETF → 구성종목 조회·DB 적재)
    if args.all_market and args.market == MARKET_ETF and rows:
        activ_rows = filter_activ_rows(rows)
        if activ_rows:
            execution_date = date.today()
            if not args.no_csv:
                activ_path = args.activ_csv
                if activ_path is None:
                    if args.activ_only:
                        activ_path = "etf_activ.csv"
                    else:
                        base, ext = os.path.splitext(csv_path or "etf_all.csv")
                        activ_path = f"{base}_activ{ext}"
                activ_path = path_with_date(activ_path, execution_date)
                save_csv(activ_rows, activ_path)
                print(f"액티브 ETF CSV 저장: {activ_path} ({len(activ_rows)}건)", file=sys.stderr)
            else:
                print(f"액티브 ETF {len(activ_rows)}건 (CSV 미저장)", file=sys.stderr)

            # 액티브 ETF 구성종목 조회 → DB 적재 (CSV는 --no-csv 미사용 시만)
            if args.activ_constituents and activ_rows:
                print("액티브 ETF 구성종목 조회 중...", file=sys.stderr)
                constituent_rows = get_activ_etf_constituents(
                    token, appkey, appsecret, activ_rows, sleep_sec=0.2
                )
                if constituent_rows:
                    if not args.no_csv:
                        const_path = args.constituents_csv or "etf_activ_constituents.csv"
                        const_path = path_with_date(const_path, execution_date)
                        saved_path = save_csv_or_fallback(constituent_rows, const_path)
                        if saved_path != const_path:
                            print("(원 경로 쓰기 불가 → 임시 폴더에 저장)", file=sys.stderr)
                        print(f"액티브 ETF 구성종목 CSV 저장: {saved_path} ({len(constituent_rows)}건)", file=sys.stderr)

                    # MariaDB ksh_stock.ACTIV_ETF 적재 (YMD=실행일자 YYYYMMDD)
                    if args.load_db:
                        try:
                            require_db_config()
                            n = load_constituents_to_mariadb(constituent_rows, execution_date)
                            print(f"MariaDB ACTIV_ETF 적재 완료: {n}건 (YMD={execution_date:%Y%m%d})", file=sys.stderr)
                        except Exception as e:
                            print(f"MariaDB 적재 실패: {e}", file=sys.stderr)
                            return 1
                else:
                    print("액티브 ETF 구성종목 조회 결과가 없습니다.", file=sys.stderr)
        elif args.activ_only:
            print("액티브 ETF가 없습니다. (한글명에 'activ' 또는 '액티브' 포함 종목 없음)", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
