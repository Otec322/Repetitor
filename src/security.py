"""Безопасность: хеширование паролей PBKDF2, подписанные сессии и CSRF-защита."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import HTTPException, Request, Response

from . import config

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_s, salt, hex_digest = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            int(iters_s),
        )
        return hmac.compare_digest(dk.hex(), hex_digest)
    except Exception:
        return False


def _sign(payload_b64: str) -> str:
    return hmac.new(
        config.SECRET_KEY.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def encode_session(data: dict[str, Any]) -> str:
    envelope = dict(data)
    envelope.setdefault("exp", int(time.time()) + config.SESSION_MAX_AGE)
    envelope.setdefault("csrf", secrets.token_urlsafe(24))
    raw = json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return f"{b64}.{_sign(b64)}"


def decode_session(token: str | None) -> dict[str, Any]:
    if not token or "." not in token:
        return {}
    b64, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(_sign(b64), sig):
        return {}
    try:
        raw = base64.urlsafe_b64decode(b64.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            return {}
        if int(data.get("exp", 0)) < int(time.time()):
            return {}
        return data
    except Exception:
        return {}


def get_session_data(request: Request) -> dict[str, Any]:
    if not hasattr(request.state, "session_data"):
        token = request.cookies.get(config.SESSION_COOKIE_NAME)
        data = decode_session(token)
        if not data:
            data = {"csrf": secrets.token_urlsafe(24)}
            request.state.session_dirty = True
        else:
            request.state.session_dirty = False
        request.state.session_data = data
    return request.state.session_data


def set_session_cookie(response: Response, data: dict[str, Any]) -> None:
    token = encode_session(data)
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=token,
        max_age=config.SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(config.SESSION_COOKIE_NAME)


def validate_csrf(request: Request, submitted_token: str | None) -> None:
    sess = get_session_data(request)
    expected = str(sess.get("csrf", ""))
    if not expected or not submitted_token or not hmac.compare_digest(expected, submitted_token):
        raise HTTPException(
            status_code=400,
            detail="Недействительный токен безопасности формы. Обновите страницу и повторите отправку.",
        )


def add_flash(request: Request, message: str, category: str = "info") -> None:
    sess = get_session_data(request)
    flashes = list(sess.get("flashes", []))
    flashes.append({"message": message, "category": category})
    sess["flashes"] = flashes[-5:]
    request.state.session_dirty = True


def pop_flashes(request: Request) -> list[dict[str, str]]:
    sess = get_session_data(request)
    flashes = list(sess.get("flashes", []))
    if flashes:
        sess["flashes"] = []
        request.state.session_dirty = True
    return flashes
