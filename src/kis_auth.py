"""한국투자증권 Open API 인증 (토큰 발급·캐시)."""
import os
import json
import logging
from datetime import datetime

import requests
from dotenv import load_dotenv

BASE_URL = "https://openapi.koreainvestment.com:9443"
TOKEN_CACHE_PATH = os.path.join(os.path.expanduser("~"), ".kis_token_cache.json")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def require_env(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(f"환경변수 {key} 가 설정되지 않았습니다.")
    return value


def load_cached_token() -> str:
    """캐시된 토큰 로드 (당일만 유효)."""
    if not os.path.exists(TOKEN_CACHE_PATH):
        return ""
    try:
        with open(TOKEN_CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        token = data.get("token", "")
        token_date = data.get("date", "")
        today = datetime.now().strftime("%Y-%m-%d")
        if token and token_date == today:
            logging.info("캐시된 토큰 사용: %s", token_date)
            return token
    except Exception as e:
        logging.warning("토큰 캐시 읽기 실패: %s", e)
    return ""


def save_cached_token(token: str) -> None:
    """토큰을 캐시 파일에 저장."""
    try:
        with open(TOKEN_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump({"date": datetime.now().strftime("%Y-%m-%d"), "token": token}, f)
    except Exception as e:
        logging.warning("토큰 캐시 쓰기 실패: %s", e)


def get_token(appkey: str, appsecret: str) -> str:
    """인증 토큰 발급 (캐시 우선)."""
    load_dotenv()
    cached = load_cached_token()
    if cached:
        return cached

    url = f"{BASE_URL}/oauth2/tokenP"
    res = requests.post(
        url,
        json={
            "grant_type": "client_credentials",
            "appkey": appkey,
            "appsecret": appsecret,
        },
        timeout=10,
    )
    res.raise_for_status()
    token = res.json()["access_token"]
    save_cached_token(token)
    logging.info("토큰 발급 및 캐시 저장 완료")
    return token
