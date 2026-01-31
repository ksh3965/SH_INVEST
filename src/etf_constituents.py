"""ETF 구성종목 조회 (한국투자증권 API: ETF 구성종목시세)."""
import logging
import time
from typing import Dict, List, Optional

import requests

from .kis_auth import BASE_URL

# 조건화면분류코드: 11216 (ETF 구성종목)
SCR_DIV_ETF_COMPONENT = "11216"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def get_etf_constituents(
    token: str,
    appkey: str,
    appsecret: str,
    etf_code: str,
    market: str = "J",
    fid_cond_scr_div_code: str = SCR_DIV_ETF_COMPONENT,
) -> List[Dict]:
    """
    ETF 구성종목시세 API로 해당 ETF의 구성종목 목록 조회.
    etf_code: 6자리 ETF 종목코드
    Returns: [{"etf_code", "constituent_code", "constituent_name", "weight", ...}, ...]
    """
    url = f"{BASE_URL}/uapi/etfetn/v1/quotations/inquire-component-stock-price"
    headers = {
        "authorization": f"Bearer {token}",
        "appkey": appkey,
        "appsecret": appsecret,
        "tr_id": "FHKST121600C0",
    }
    # _1 접미사 파라미터: ETN 등 일부 상품에서 필수 (동일 값 사용)
    etf = etf_code.strip()
    params = {
        "FID_COND_MRKT_DIV_CODE": market,
        "FID_COND_MRKT_DIV_CODE_1": market,
        "FID_INPUT_ISCD": etf,
        "FID_INPUT_ISCD_1": etf,
        "FID_COND_SCR_DIV_CODE": fid_cond_scr_div_code,
    }

    try:
        res = requests.get(url, headers=headers, params=params, timeout=15)
        res.raise_for_status()
        data = res.json()
        if data.get("rt_cd") != "0":
            logging.warning("ETF 구성종목 조회 실패 %s: %s", etf_code, data.get("msg1", ""))
            return []

        output2 = data.get("output2")
        if not output2 or not isinstance(output2, list):
            return []

        # output2: 구성종목코드, 한글명, 비중, 1주 현재가(stck_prpr/prpr) 등
        rows: List[Dict] = []
        for item in output2:
            if not isinstance(item, dict):
                continue
            def _str(v):
                return str(v).strip() if v is not None else ""
            # PRICE = 주식 1주의 현재가 (stck_prpr 또는 prpr만 사용, 전일대비 등 제외)
            price_1share = _str(item.get("stck_prpr") or item.get("prpr") or "")
            rows.append({
                "constituent_code": _str(item.get("stck_shrn_iscd") or item.get("prdt_code")),
                "constituent_name": _str(item.get("hts_kor_isnm") or item.get("prdt_name")),
                "weight": _str(item.get("etf_cnfg_issu_rlim")),
                "price": price_1share,
                "eval_amt": _str(item.get("etf_vltn_amt")),
            })
        return rows
    except Exception as e:
        logging.warning("ETF 구성종목 조회 예외 %s: %s", etf_code, e)
        return []


def get_activ_etf_constituents(
    token: str,
    appkey: str,
    appsecret: str,
    activ_rows: List[Dict],
    sleep_sec: float = 0.2,
) -> List[Dict]:
    """
    액티브 ETF 목록(activ_rows)에 대해 각 ETF의 구성종목을 조회해 하나의 리스트로 반환.
    각 행에 etf_code, etf_name을 붙여서 반환.
    """
    result: List[Dict] = []
    for i, row in enumerate(activ_rows):
        if i > 0 and sleep_sec:
            time.sleep(sleep_sec)
        etf_code = (row.get("code") or "").strip()
        # ETF_NM에는 약어 사용 (name_abrv), 없으면 전체명(name)
        etf_name = (row.get("name_abrv") or row.get("name") or "").strip()
        if not etf_code or len(etf_code) != 6:
            continue
        constituents = get_etf_constituents(token, appkey, appsecret, etf_code)
        for c in constituents:
            result.append({
                "etf_code": etf_code,
                "etf_name": etf_name,
                "constituent_code": c.get("constituent_code", ""),
                "constituent_name": c.get("constituent_name", ""),
                "weight": c.get("weight", ""),
                "price": c.get("price", ""),
                "eval_amt": c.get("eval_amt", ""),
            })
    return result
