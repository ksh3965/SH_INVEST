"""한국투자증권 API로 주식 코드·한글명·가격 조회."""
import logging
import time
from typing import Dict, List, Optional

import requests

from .kis_auth import BASE_URL

# 코스피: J, 코스닥: Q, ETF 전용: E (API 조회 시에는 J 사용)
MARKET_KOSPI = "J"
MARKET_KOSDAQ = "Q"
MARKET_ETF = "E"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def get_stock_name(
    token: str, appkey: str, appsecret: str, stock_code: str
) -> tuple:
    """
    종목 한글명 조회 (search-info, CTPF1002R).
    Returns: (name_abrv, name_full) - 약어(prdt_abrv_name), 전체명(hts_kor_isnm 등).
    """
    url = f"{BASE_URL}/uapi/domestic-stock/v1/quotations/search-info"
    headers = {
        "authorization": f"Bearer {token}",
        "appkey": appkey,
        "appsecret": appsecret,
        "tr_id": "CTPF1002R",
    }
    params = {"PDNO": stock_code, "PRDT_TYPE_CD": "300"}

    try:
        res = requests.get(url, headers=headers, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        if data.get("rt_cd") != "0":
            return ("", "")
        output = data.get("output", {})
        if isinstance(output, list) and output:
            output = output[0]
        name_abrv = (output.get("prdt_abrv_name") or "").strip()
        name_full = (
            output.get("hts_kor_isnm")
            or output.get("prdt_name")
            or output.get("prdt_eng_name")
            or ""
        ).strip()
        return (name_abrv, name_full)
    except Exception as e:
        logging.debug("종목명 조회 실패 %s: %s", stock_code, e)
        return ("", "")


def get_stock_price(
    token: str,
    appkey: str,
    appsecret: str,
    stock_code: str,
    market: str = MARKET_KOSPI,
) -> Optional[Dict]:
    """주식 현재가 조회 (inquire-price). market: J=코스피, Q=코스닥."""
    url = f"{BASE_URL}/uapi/domestic-stock/v1/quotations/inquire-price"
    headers = {
        "authorization": f"Bearer {token}",
        "appkey": appkey,
        "appsecret": appsecret,
        "tr_id": "FHKST01010100",
    }
    params = {
        "fid_cond_mrkt_div_code": market,
        "fid_input_iscd": stock_code,
    }

    try:
        res = requests.get(url, headers=headers, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        if data.get("rt_cd") != "0":
            logging.warning("가격 조회 실패 %s: %s", stock_code, data.get("msg1", ""))
            return None
        return data.get("output") if isinstance(data.get("output"), dict) else None
    except Exception as e:
        logging.warning("가격 조회 예외 %s: %s", stock_code, e)
        return None


def get_stock_info(
    token: str,
    appkey: str,
    appsecret: str,
    stock_code: str,
    market: str = MARKET_KOSPI,
) -> Dict:
    """
    주식 코드·한글명·가격 한 번에 조회.
    Returns: {"code", "name", "name_abrv", "price", "market", ...}
    name: 표시용(약어 우선), name_abrv: 약어(DB ETF_NM 등에 사용).
    """
    price_data = get_stock_price(token, appkey, appsecret, stock_code, market)
    name_abrv, name_full = get_stock_name(token, appkey, appsecret, stock_code)
    if not name_full and price_data:
        name_full = price_data.get("hts_kor_isnm") or price_data.get("stck_kor_isnm") or ""
    name = name_abrv or name_full or ""

    # 현재가: output 필드명은 stck_prpr 등
    price = ""
    if price_data:
        price = (
            price_data.get("stck_prpr")
            or price_data.get("prpr")
            or str(price_data.get("stck_prpr", ""))
        )

    return {
        "code": stock_code,
        "name": name,
        "name_abrv": name_abrv or name,
        "price": price,
        "market": market,
    }


def get_stocks_info(
    token: str,
    appkey: str,
    appsecret: str,
    stock_codes: List[str],
    market: str = MARKET_KOSPI,
    sleep_sec: float = 0.0,
) -> List[Dict]:
    """여러 종목의 코드·한글명·가격 조회. stock_codes: 6자리 종목코드 리스트.
    sleep_sec: 종목당 API 호출 간격(초). 대량 조회 시 제한 완화용."""
    result = []
    for i, code in enumerate(stock_codes):
        if sleep_sec and i > 0:
            time.sleep(sleep_sec)
        code = (code or "").strip()
        if not code or len(code) != 6:
            continue
        info = get_stock_info(token, appkey, appsecret, code, market)
        result.append(info)
    return result
