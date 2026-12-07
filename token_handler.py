"""Přihlášení ke Škole OnLine a práce s tokeny.

Tokeny se ukládají do souboru ``token`` vedle skriptu (první řádek access
token, druhý refresh token). Přihlašovací údaje se berou z proměnných
prostředí ``SKOLAONLINE_USERNAME`` / ``SKOLAONLINE_PASSWORD``, jinak ze
souboru ``credentials`` (první řádek jméno, druhý heslo).
"""

import logging
import os
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
TOKEN_FILE = BASE_DIR / "token"
CREDENTIALS_FILE = BASE_DIR / "credentials"

# Školy na vlastní instanci (např. Plzeň) si adresu přepíšou proměnnou prostředí.
BASE_URL = os.environ.get(
    "SKOLAONLINE_URL", "https://aplikace.skolaonline.cz/solapi/api"
).rstrip("/")
TOKEN_URL = BASE_URL + "/connect/token"
CLIENT_ID = "test_client"
TIMEOUT = 30


class AuthError(Exception):
    """Přihlášení se nepovedlo (chybí údaje, špatné heslo, …)."""


def read_credentials():
    """Vrátí (jméno, heslo) z prostředí nebo ze souboru ``credentials``."""
    username = os.environ.get("SKOLAONLINE_USERNAME")
    password = os.environ.get("SKOLAONLINE_PASSWORD")
    if username and password:
        return username.strip(), password

    if not CREDENTIALS_FILE.is_file():
        raise AuthError(
            f"Chybí přihlašovací údaje. Vytvoř soubor {CREDENTIALS_FILE} "
            "(první řádek uživatelské jméno, druhý heslo), nebo nastav "
            "SKOLAONLINE_USERNAME a SKOLAONLINE_PASSWORD."
        )
    lines = CREDENTIALS_FILE.read_text(encoding="utf-8-sig").splitlines()
    lines = [line for line in lines if line.strip()]
    if len(lines) < 2:
        raise AuthError(
            f"Soubor {CREDENTIALS_FILE} musí mít dva řádky: jméno a heslo."
        )
    return lines[0].strip(), lines[1].strip("\r\n")


def _token_request(data):
    try:
        return requests.post(
            TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={"client_id": CLIENT_ID, **data},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise AuthError(f"Server Školy OnLine není dostupný: {exc}") from exc


def _save(response):
    try:
        payload = response.json()
        access_token = payload["access_token"]
    except (ValueError, KeyError, TypeError) as exc:
        raise AuthError("Server při přihlášení nevrátil přístupový token.") from exc
    # Server nemusí při obnově poslat nový refresh token – pak platí ten starý.
    refresh_token = payload.get("refresh_token") or read_refresh_token() or ""
    write_token(access_token, refresh_token)
    return access_token


def write_token(access, refresh):
    """Uloží oba tokeny do souboru čitelného jen pro vlastníka."""
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        # Starší verze soubor zakládaly čitelný pro všechny – práva se proto
        # zpřísní dřív, než se do něj nový token zapíše.
        try:
            os.chmod(TOKEN_FILE, 0o600)
        except OSError:
            pass  # např. Windows
        handle.truncate(0)
        handle.write(f"{access}\n{refresh}")


def _read_token_line(index):
    try:
        lines = TOKEN_FILE.read_text(encoding="utf-8").split("\n")
    except OSError:
        return None
    if len(lines) <= index or not lines[index].strip():
        return None
    return lines[index].strip()


def read_access_token():
    return _read_token_line(0)


def read_refresh_token():
    return _read_token_line(1)


def token_login():
    """Přihlásí se jménem a heslem, uloží tokeny a vrátí access token."""
    username, password = read_credentials()
    logging.info("Přihlašuji se jménem a heslem")
    response = _token_request(
        {
            "grant_type": "password",
            "username": username,
            "password": password,
            "scope": "openid offline_access profile sol_api",
        }
    )
    if response.status_code != 200:
        try:
            detail = response.json().get("error_description") or response.text
        except (ValueError, AttributeError):
            detail = response.text
        detail = " ".join(str(detail).split())[:200]
        if response.status_code in (400, 401):
            raise AuthError(
                "Škola OnLine přihlášení odmítla – zkontroluj jméno a heslo "
                f"({detail.strip()})"
            )
        raise AuthError(f"Přihlášení selhalo: {response.status_code} {detail}")
    return _save(response)


def refresh_login():
    """Zkusí obnovit access token refresh tokenem. Vrací token, nebo None."""
    refresh_token = read_refresh_token()
    if not refresh_token:
        return None
    logging.info("Obnovuji token refresh tokenem")
    response = _token_request(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "scope": "offline_access sol_api",
        }
    )
    if response.status_code != 200:
        logging.info("Refresh token odmítnut (%s)", response.status_code)
        return None
    return _save(response)


def credentials_changed():
    """Soubor ``credentials`` je novější než uložené tokeny.

    Tokeny pak můžou patřit jinému účtu, a nesmí se proto použít ani obnovit.
    """
    try:
        return CREDENTIALS_FILE.stat().st_mtime > TOKEN_FILE.stat().st_mtime
    except OSError:
        return False


def renew_token():
    """Nový access token: nejdřív refresh tokenem, pak jménem a heslem."""
    if credentials_changed():
        return token_login()
    return refresh_login() or token_login()


def get_token_from_file():
    """Vrátí uložený access token; když žádný není, přihlásí se."""
    if credentials_changed():
        return token_login()
    return read_access_token() or renew_token()
