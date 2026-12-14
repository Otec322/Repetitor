"""Общие зависимости, шаблонизатор Jinja2 и хелперы контекста."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates

from . import config
from .database import get_connection
from .security import get_session_data, pop_flashes

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

DAY_NAMES = {
    1: "Понедельник",
    2: "Вторник",
    3: "Среда",
    4: "Четверг",
    5: "Пятница",
    6: "Суббота",
    7: "Воскресенье",
}

FORMAT_LABELS = {
    "online": "Онлайн",
    "offline": "Очно",
    "both": "Онлайн и очно",
}

LESSON_STATUS_LABELS = {
    "scheduled": "Запланировано",
    "confirmed": "Подтверждено",
    "completed": "Завершено",
    "cancelled": "Отменено",
}

REQUEST_STATUS_LABELS = {
    "open": "Открыта",
    "matched": "Репетитор выбран",
    "closed": "Закрыта",
}

OFFER_STATUS_LABELS = {
    "pending": "На рассмотрении",
    "accepted": "Принято",
    "declined": "Отклонено",
}

GOALS = [
    "Подготовка к ЕГЭ",
    "Подготовка к ОГЭ",
    "Повышение успеваемости",
    "Разговорная практика",
    "Олимпиады и поступление",
    "Профессиональные навыки",
]

LEVEL_LABELS = [
    "Начальная школа",
    "5–9 класс / ОГЭ",
    "10–11 класс / ЕГЭ",
    "ВУЗ и взрослые",
]


def get_current_user(request: Request) -> dict[str, Any] | None:
    if hasattr(request.state, "current_user"):
        return request.state.current_user
    sess = get_session_data(request)
    user_id = sess.get("user_id")
    if not user_id:
        request.state.current_user = None
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, email, full_name, phone, city, role, is_active, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None or not row["is_active"]:
            sess.pop("user_id", None)
            request.state.session_dirty = True
            request.state.current_user = None
            return None
        user = dict(row)
        request.state.current_user = user
        return user
    finally:
        conn.close()


def require_user(request: Request, roles: tuple[str, ...] | None = None) -> dict[str, Any]:
    user = get_current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Необходимо войти в систему.")
    if roles and user["role"] not in roles:
        raise HTTPException(status_code=403, detail="Недостаточно прав для выполнения этого действия.")
    return user


def base_context(request: Request, **extra: Any) -> dict[str, Any]:
    sess = get_session_data(request)
    user = get_current_user(request)
    unread_count = 0
    if user:
        conn = get_connection()
        try:
            unread_count = conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                (user["id"],),
            ).fetchone()[0]
        finally:
            conn.close()
    ctx = {
        "request": request,
        "app_title": config.APP_TITLE,
        "current_user": user,
        "csrf_token": sess.get("csrf", ""),
        "flashes": pop_flashes(request),
        "unread_notifications": unread_count,
        "day_names": DAY_NAMES,
        "format_labels": FORMAT_LABELS,
        "lesson_status_labels": LESSON_STATUS_LABELS,
        "request_status_labels": REQUEST_STATUS_LABELS,
        "offer_status_labels": OFFER_STATUS_LABELS,
        "goals_list": GOALS,
        "levels_list": LEVEL_LABELS,
    }
    ctx.update(extra)
    return ctx


def initials(full_name: str) -> str:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "НП"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


templates.env.filters["initials"] = initials
