"""Tenká vrstva nad REST API Školy OnLine.

Specifikace API (OpenAPI): https://aplikace.skolaonline.cz/solapi/swagger/v1/swagger.json
"""

import datetime

import requests

import token_handler

API_URL = token_handler.BASE_URL + "/v1/"


class ApiError(Exception):
    """API vrátilo chybu, kterou nejde vyřešit novým přihlášením."""


def _send(path, params, token):
    try:
        return requests.get(
            API_URL + path.lstrip("/"),
            params={k: v for k, v in (params or {}).items() if v is not None},
            headers={"Authorization": f"Bearer {token}"},
            timeout=token_handler.TIMEOUT,
        )
    except requests.RequestException as exc:
        raise ApiError(f"Server Školy OnLine není dostupný: {exc}") from exc


def _error_message(response):
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        for key in ("userMessage", "message", "error_description", "title"):
            if payload.get(key):
                return str(payload[key])
    return response.text.strip()[:200] or response.reason


def get(path, params=None):
    """GET na API; při vypršeném tokenu se jednou přihlásí znovu. Vrací JSON."""
    response = _send(path, params, token_handler.get_token_from_file())
    if response.status_code == 401:
        response = _send(path, params, token_handler.renew_token())
    if response.status_code == 401:
        raise ApiError("Přihlášení bylo odmítnuto i po obnovení tokenu.")
    if not response.ok:
        raise ApiError(f"{response.status_code}: {_error_message(response)}")
    try:
        return response.json()
    except ValueError as exc:
        raise ApiError(f"Server u {path} nevrátil JSON.") from exc


def api_date(value):
    """Datum/čas ve tvaru, který API očekává."""
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%dT%H:%M:%S.000")
    return value.strftime("%Y-%m-%dT00:00:00.000")


def parse_date(text):
    """Datum z API ("2026-12-07T14:32:10.35") na datetime; None při chybě."""
    if not text:
        return None
    text = text.strip().replace("Z", "")
    head, _, fraction = text.partition(".")
    try:
        parsed = datetime.datetime.fromisoformat(head)
    except ValueError:
        return None
    if fraction.isdigit():
        parsed = parsed.replace(microsecond=int(fraction[:6].ljust(6, "0")))
    return parsed
