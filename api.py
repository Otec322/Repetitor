from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from flask import Blueprint, jsonify, make_response, request

from src.database import db_session

CBR_JSON_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
OPEN_ER_URL = "https://open.er-api.com/v6/latest/RUB"
CBR_XML_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
DEFAULT_TIMEOUT_SEC = 6.0
CACHE_TTL_SEC = 600.0

SUPPORTED_CURRENCIES: dict[str, dict[str, str]] = {
    "USD": {"name": "Доллар США", "symbol": "$"},
    "EUR": {"name": "Евро", "symbol": "€"},
    "CNY": {"name": "Китайский юань", "symbol": "¥"},
    "KZT": {"name": "Казахстанский тенге", "symbol": "₸"},
}

DEMO_XML_PAYLOAD = """<?xml version="1.0" encoding="windows-1251"?>
<ValCurs Date="22.12.2026" name="Foreign Currency Market">
  <Valute ID="R01235"><CharCode>USD</CharCode><Nominal>1</Nominal><Name>Доллар США</Name><Value>91,5000</Value></Valute>
  <Valute ID="R01239"><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Евро</Name><Value>98,4000</Value></Valute>
  <Valute ID="R01375"><CharCode>CNY</CharCode><Nominal>1</Nominal><Name>Китайский юань</Name><Value>12,6000</Value></Valute>
  <Valute ID="R01335"><CharCode>KZT</CharCode><Nominal>100</Nominal><Name>Тенге</Name><Value>18,2000</Value></Valute>
</ValCurs>""".encode("windows-1251")

_RATES_CACHE: dict[str, Any] = {"ts": 0.0, "payload": None}

api_bp = Blueprint("api", __name__, url_prefix="/api")

class CurrencyApiError(Exception):
    pass

def clear_rate_cache() -> None:
    _RATES_CACHE["ts"] = 0.0
    _RATES_CACHE["payload"] = None

def get_api_mode(override_mode: str | None = None) -> str:
    raw = (override_mode if override_mode is not None else os.environ.get("CURRENCY_API_MODE", "live")).strip().lower()
    if raw in ("live", "demo", "offline"):
        return raw
    return "live"

def get_api_timeout(override_timeout: float | None = None) -> float:
    if override_timeout is not None:
        return float(override_timeout)
    raw = os.environ.get("CURRENCY_API_TIMEOUT", str(DEFAULT_TIMEOUT_SEC)).strip()
    try:
        value = float(raw)
        return value if value > 0 else DEFAULT_TIMEOUT_SEC
    except ValueError:
        return DEFAULT_TIMEOUT_SEC

def _parse_cbr_xml(raw_bytes: bytes) -> dict[str, Any]:
    if not raw_bytes or not raw_bytes.strip():
        raise CurrencyApiError("Внешний сервис курсов валют вернул пустой ответ.")
    try:
        root = ET.fromstring(raw_bytes)
    except ET.ParseError as exc:
        raise CurrencyApiError("Внешний сервис курсов валют вернул некорректный формат XML.") from exc

    raw_date = (root.attrib.get("Date") or "").strip()
    parts = raw_date.split(".")
    rate_date = f"{parts[2]}-{parts[1]}-{parts[0]}" if len(parts) == 3 else (raw_date or "актуальная дата")

    rates: dict[str, float] = {}
    for item in root.findall("Valute"):
        code = (item.findtext("CharCode") or "").strip().upper()
        val_text = (item.findtext("Value") or "").strip().replace(",", ".")
        nom_text = (item.findtext("Nominal") or "1").strip().replace(",", ".")
        if not code or not val_text:
            continue
        try:
            val = float(val_text)
            nom = float(nom_text)
            if val > 0 and nom > 0:
                rates[code] = val / nom
        except ValueError:
            continue
    if not rates:
        raise CurrencyApiError("В ответе сервиса курсов валют не найдены курсы.")
    return {"date": rate_date, "rates": rates, "source": "Банк России (cbr.ru)"}

def _parse_cbr_json(raw_bytes: bytes) -> dict[str, Any]:
    if not raw_bytes or not raw_bytes.strip():
        raise CurrencyApiError("Пустой ответ от cbr-xml-daily.ru.")
    try:
        data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise CurrencyApiError("Некорректный JSON от cbr-xml-daily.ru.") from exc
    valute = data.get("Valute") if isinstance(data, dict) else None
    if not isinstance(valute, dict):
        raise CurrencyApiError("Отсутствует блок Valute.")
    rates: dict[str, float] = {}
    for code, entry in valute.items():
        if not isinstance(entry, dict):
            continue
        try:
            val = float(entry["Value"])
            nom = float(entry.get("Nominal", 1))
            if val > 0 and nom > 0:
                rates[str(code).upper()] = val / nom
        except (KeyError, TypeError, ValueError):
            continue
    if not rates:
        raise CurrencyApiError("Курсы не найдены в ответе cbr-xml-daily.ru.")
    raw_date = str(data.get("Date") or "").strip()
    return {"date": raw_date[:10] if len(raw_date) >= 10 else "актуальная дата", "rates": rates, "source": "ЦБ РФ (cbr-xml-daily.ru)"}

def _parse_open_er_json(raw_bytes: bytes) -> dict[str, Any]:
    if not raw_bytes or not raw_bytes.strip():
        raise CurrencyApiError("Пустой ответ от open.er-api.com.")
    try:
        data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise CurrencyApiError("Некорректный JSON от open.er-api.com.") from exc
    if not isinstance(data, dict) or data.get("result") != "success":
        raise CurrencyApiError("Неуспешный ответ open.er-api.com.")
    raw_rates = data.get("rates")
    if not isinstance(raw_rates, dict):
        raise CurrencyApiError("Отсутствует блок rates.")
    rates: dict[str, float] = {}
    for code in SUPPORTED_CURRENCIES:
        val = raw_rates.get(code)
        if isinstance(val, (int, float)) and val > 0:
            rates[code] = 1.0 / float(val)
    if not rates:
        raise CurrencyApiError("Нужные валюты отсутствуют в open.er-api.com.")
    raw_date = str(data.get("time_last_update_utc") or "").strip()
    return {"date": raw_date[:16] if raw_date else "актуальная дата", "rates": rates, "source": "ExchangeRate-API (open.er-api.com)"}

def _fetch_url(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json, application/xml, text/xml, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NastavnikPro/2.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                raise CurrencyApiError(f"Внешний сервис курсов валют вернул код HTTP {status}.")
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise CurrencyApiError(f"Внешний сервис курсов валют вернул ошибку HTTP {exc.code}.") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise CurrencyApiError("Превышено время ожидания ответа от сервиса курсов валют.") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise CurrencyApiError("Превышено время ожидания ответа от сервиса курсов валют.") from exc
        raise CurrencyApiError("Не удалось подключиться к внешнему сервису курсов валют.") from exc

def fetch_exchange_rates(
    mode: str | None = None,
    timeout: float | None = None,
    url: str | None = None,
) -> tuple[dict[str, Any], bool]:
    active_mode = get_api_mode(mode)
    if active_mode == "offline":
        raise CurrencyApiError("Внешний сервис курсов валют временно недоступен (режим проверки сбоя).")
    if active_mode == "demo":
        return _parse_cbr_xml(DEMO_XML_PAYLOAD), True

    active_timeout = get_api_timeout(timeout)
    if url is not None:
        raw = _fetch_url(url, active_timeout)
        return _parse_cbr_xml(raw), False

    now = time.monotonic()
    if _RATES_CACHE["payload"] is not None and (now - _RATES_CACHE["ts"]) < CACHE_TTL_SEC:
        return dict(_RATES_CACHE["payload"]), False

    providers = (
        (CBR_JSON_URL, _parse_cbr_json),
        (OPEN_ER_URL, _parse_open_er_json),
        (CBR_XML_URL, _parse_cbr_xml),
    )
    last_error: Exception | None = None
    for provider_url, parser in providers:
        try:
            raw = _fetch_url(provider_url, active_timeout)
            parsed = parser(raw)
            _RATES_CACHE["ts"] = now
            _RATES_CACHE["payload"] = dict(parsed)
            return parsed, False
        except CurrencyApiError as exc:
            last_error = exc
            continue

    raise CurrencyApiError(str(last_error) if last_error else "Внешний сервис курсов валют временно недоступен.")

def convert_rub_amount(
    amount_rub: float | int,
    currency_code: str,
    mode: str | None = None,
    timeout: float | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    code = (currency_code or "").strip().upper()
    if code not in SUPPORTED_CURRENCIES:
        return {
            "ok": False,
            "currency": code,
            "amount_rub": float(amount_rub),
            "error": "Выбрана неподдерживаемая валюта. Доступны USD, EUR, CNY и KZT.",
            "is_demo": False,
        }

    try:
        payload, is_demo = fetch_exchange_rates(mode=mode, timeout=timeout, url=url)
        unit_rate = payload.get("rates", {}).get(code)
        if unit_rate is None or unit_rate <= 0:
            raise CurrencyApiError(f"В ответе сервиса не найден курс для валюты {code}.")

        converted = round(float(amount_rub) / float(unit_rate), 2)
        meta = SUPPORTED_CURRENCIES[code]

        return {
            "ok": True,
            "currency": code,
            "currency_name": meta["name"],
            "symbol": meta["symbol"],
            "amount_rub": float(amount_rub),
            "converted": converted,
            "rate": round(float(unit_rate), 4),
            "rate_date": payload["date"],
            "source_label": payload.get("source", "Банк России"),
            "is_demo": is_demo,
            "error": None,
        }
    except CurrencyApiError as exc:
        return {
            "ok": False,
            "currency": code,
            "amount_rub": float(amount_rub),
            "error": str(exc),
            "is_demo": False,
        }

@api_bp.route("/currency/convert", methods=["GET"])
def api_currency_convert():
    currency = (request.args.get("currency") or "USD").strip().upper()
    tutor_id_raw = (request.args.get("tutor_id") or "").strip()
    request_id_raw = (request.args.get("request_id") or "").strip()
    amount_raw = (request.args.get("amount") or "").strip()
    mode = (request.args.get("mode") or "").strip() or None

    tutor_id: int | None = None
    tutor_name: str | None = None
    req_id: int | None = None

    if tutor_id_raw:
        if not tutor_id_raw.isdigit():
            return make_response(jsonify({"ok": False, "detail": "Некорректный tutor_id."}), 400)
        tutor_id = int(tutor_id_raw)
        with db_session() as conn:
            row = conn.execute(
                """
                SELECT u.full_name, tp.hourly_rate
                FROM users u
                JOIN tutor_profiles tp ON tp.user_id = u.id
                WHERE u.id = ? AND u.role = 'tutor' AND u.is_active = 1
                """,
                (tutor_id,),
            ).fetchone()
        if not row:
            return make_response(jsonify({"ok": False, "detail": "Репетитор не найден."}), 404)
        amount_rub = float(row["hourly_rate"])
        tutor_name = row["full_name"]
    elif request_id_raw:
        if not request_id_raw.isdigit():
            return make_response(jsonify({"ok": False, "detail": "Некорректный request_id."}), 400)
        req_id = int(request_id_raw)
        with db_session() as conn:
            row = conn.execute("SELECT title, budget_per_hour FROM learning_requests WHERE id = ?", (req_id,)).fetchone()
        if not row:
            return make_response(jsonify({"ok": False, "detail": "Заявка не найдена."}), 404)
        amount_rub = float(row["budget_per_hour"])
    elif amount_raw:
        try:
            amount_rub = float(amount_raw.replace(",", "."))
        except ValueError:
            return make_response(jsonify({"ok": False, "detail": "Некорректный параметр amount."}), 400)
        if amount_rub <= 0:
            return make_response(jsonify({"ok": False, "detail": "Параметр amount должен быть больше нуля."}), 400)
    else:
        return make_response(jsonify({"ok": False, "detail": "Укажите параметр tutor_id, request_id или amount."}), 400)

    result = convert_rub_amount(amount_rub, currency, mode=mode)
    if tutor_id is not None:
        result["tutor_id"] = tutor_id
        result["tutor_name"] = tutor_name
    if req_id is not None:
        result["request_id"] = req_id

    status_code = 200 if result.get("ok") else 502
    return make_response(jsonify(result), status_code)
