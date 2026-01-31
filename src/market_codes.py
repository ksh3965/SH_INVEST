"""시장별 전체 종목코드 조회 (FinanceDataReader)."""
from typing import List

from .stock_info import MARKET_ETF, MARKET_KOSDAQ, MARKET_KOSPI


def _codes_from_dataframe(df) -> List[str]:
    """DataFrame에서 6자리 종목코드 리스트 추출 (공통)."""
    if df is None or df.empty:
        return []
    code_col = None
    for col in ("Code", "Symbol", "ShortCode", "FullCode"):
        if col in df.columns:
            code_col = col
            break
    if code_col is None:
        return []
    codes: List[str] = []
    for val in df[code_col]:
        code = str(val).strip().split(".")[0]
        if code and code.isdigit():
            codes.append(code.zfill(6))
    return codes


def get_etf_codes() -> List[str]:
    """국내 ETF 종목코드 목록 반환 (FinanceDataReader ETF/KR)."""
    import FinanceDataReader as fdr

    df = fdr.StockListing("ETF/KR")
    return _codes_from_dataframe(df)


def get_market_codes(market: str, include_etf: bool = False) -> List[str]:
    """
    코스피(J), 코스닥(Q), ETF(E) 시장의 상장 종목코드 목록 반환.
    market: "J" = KOSPI, "Q" = KOSDAQ, "E" = ETF만
    include_etf: True면 해당 시장 종목 + 국내 ETF 종목 포함 (E 선택 시 무시)
    Returns: 6자리 종목코드 문자열 리스트
    """
    import FinanceDataReader as fdr

    if market == MARKET_ETF:
        return get_etf_codes()
    if market == MARKET_KOSPI:
        df = fdr.StockListing("KOSPI")
    elif market == MARKET_KOSDAQ:
        df = fdr.StockListing("KOSDAQ")
    else:
        return []

    codes = _codes_from_dataframe(df)
    if include_etf and market != MARKET_ETF:
        etf_codes = get_etf_codes()
        seen = set(codes)
        for c in etf_codes:
            if c not in seen:
                seen.add(c)
                codes.append(c)
    return codes
