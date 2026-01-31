"""MariaDB 적재: 액티브 ETF 구성종목 → ksh_stock.ACTIV_ETF."""
import logging
from datetime import date
from typing import Any, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# 테이블: YMD, ETF_CODE, ETF_NM, CODE, CODE_NM, WEIGHT(비중 소수2자리), PRICE(1주가 정수)
TABLE_ACTIV_ETF = "ACTIV_ETF"
CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE_ACTIV_ETF} (
  YMD       VARCHAR(8)    NOT NULL COMMENT '실행일자 YYYYMMDD',
  ETF_CODE  VARCHAR(20)   NOT NULL COMMENT 'ETF 종목코드',
  ETF_NM    VARCHAR(200)  NULL COMMENT 'ETF 한글명',
  CODE      VARCHAR(20)   NOT NULL COMMENT '구성종목 코드',
  CODE_NM   VARCHAR(200)  NULL COMMENT '구성종목 한글명',
  WEIGHT    DECIMAL(20,2) NULL COMMENT '구성종목 비중',
  PRICE     BIGINT        NULL COMMENT '구성종목 1주 현재가',
  PRIMARY KEY (YMD, ETF_CODE, CODE)
) COMMENT '액티브 ETF 구성종목';
"""


def get_db_config() -> Dict[str, Any]:
    """환경변수에서 MariaDB 연결 정보 로드. 미설정 시 기본: 127.0.0.1, root/root, 3306, ksh_stock."""
    import os
    from dotenv import load_dotenv
    load_dotenv()
    return {
        "host": os.environ.get("MARIADB_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MARIADB_PORT", "3306")),
        "user": os.environ.get("MARIADB_USER", "root"),
        "password": os.environ.get("MARIADB_PASSWORD", "root"),
        "database": os.environ.get("MARIADB_DATABASE", "ksh_stock"),
        "charset": "utf8mb4",
    }


def load_constituents_to_mariadb(
    constituent_rows: List[Dict],
    execution_date: date,
    db_config: Optional[Dict[str, Any]] = None,
) -> int:
    """
    액티브 ETF 구성종목을 MariaDB ksh_stock.ACTIV_ETF에 적재.
    constituent_rows: get_activ_etf_constituents() 반환 형태 (etf_code, etf_name, constituent_code, constituent_name, ...)
    execution_date: 실행일자 (YMD 컬럼에 YYYYMMDD로 저장)
    Returns: INSERT된 행 수 (REPLACE 사용 시 동일일자 재실행 시 덮어씀)
    """
    import pymysql

    if not constituent_rows:
        return 0
    config = db_config or get_db_config()
    if not config.get("user"):
        raise RuntimeError("MariaDB 연결을 위해 환경변수 MARIADB_USER 를 설정하세요.")

    ymd = execution_date.strftime("%Y%m%d")
    conn = pymysql.connect(**config)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
            # 기존 테이블에 WEIGHT, PRICE 컬럼이 없으면 추가 (이미 있으면 1060 무시)
            for col_def in [
                "ADD COLUMN WEIGHT DECIMAL(20,2) NULL COMMENT '구성종목 비중'",
                "ADD COLUMN PRICE BIGINT NULL COMMENT '구성종목 1주 현재가'",
            ]:
                try:
                    cur.execute(f"ALTER TABLE {TABLE_ACTIV_ETF} {col_def}")
                except pymysql.err.OperationalError as e:
                    if e.args[0] != 1060:  # 1060 = Duplicate column name
                        raise
            # 기존 컬럼이 VARCHAR였을 수 있으므로 숫자형으로 변경
            for modify in [
                "MODIFY COLUMN WEIGHT DECIMAL(20,2) NULL COMMENT '구성종목 비중'",
                "MODIFY COLUMN PRICE BIGINT NULL COMMENT '구성종목 1주 현재가'",
            ]:
                try:
                    cur.execute(f"ALTER TABLE {TABLE_ACTIV_ETF} {modify}")
                except pymysql.err.OperationalError:
                    pass  # 컬럼 없거나 이미 동일 타입이면 무시
            # 동일 YMD 재실행 시 기존 데이터 제거 후 삽입
            cur.execute(f"DELETE FROM {TABLE_ACTIV_ETF} WHERE YMD = %s", (ymd,))

            def _weight_val(s):
                s = (s or "").strip().replace(",", "")
                if not s:
                    return None
                try:
                    return round(float(s), 2)
                except (ValueError, TypeError):
                    return None

            def _price_val(s):
                s = (s or "").strip().replace(",", "")
                if not s:
                    return None
                try:
                    return int(float(s))
                except (ValueError, TypeError):
                    return None

            insert_sql = f"""
                INSERT INTO {TABLE_ACTIV_ETF} (YMD, ETF_CODE, ETF_NM, CODE, CODE_NM, WEIGHT, PRICE)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            rows = []
            for r in constituent_rows:
                rows.append((
                    ymd,
                    (r.get("etf_code") or "").strip(),
                    (r.get("etf_name") or "").strip(),
                    (r.get("constituent_code") or "").strip(),
                    (r.get("constituent_name") or "").strip(),
                    _weight_val(r.get("weight")),
                    _price_val(r.get("price")),
                ))
            cur.executemany(insert_sql, rows)
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def require_db_config() -> Dict[str, Any]:
    """DB 적재 시 필요한 연결 정보 확인 후 반환."""
    config = get_db_config()
    if not config.get("user"):
        raise RuntimeError("MariaDB 적재를 위해 .env에 MARIADB_USER, MARIADB_PASSWORD 를 설정하세요.")
    return config
