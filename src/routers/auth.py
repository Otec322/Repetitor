"""Аутентификация и регистрация пользователей «НаставникПро»."""
from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..database import db_session
from ..deps import base_context, get_current_user, templates
from ..security import (
    add_flash,
    clear_session_cookie,
    hash_password,
    set_session_cookie,
    validate_csrf,
    verify_password,
)

router = APIRouter()
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if get_current_user(request):
        return RedirectResponse("/cabinet", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="auth/register.html",
        context=base_context(request, form={}),
    )


@router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    csrf_token: str = Form(""),
    full_name: str = Form(""),
    email: str = Form(""),
    city: str = Form("Москва"),
    phone: str = Form(""),
    role: str = Form("student"),
    password: str = Form(""),
    password_confirm: str = Form(""),
):
    validate_csrf(request, csrf_token)
    full_name = full_name.strip()
    email = email.strip().lower()
    city = city.strip() or "Москва"
    phone = phone.strip()

    errors: list[str] = []
    if len(full_name) < 2 or len(full_name) > 120:
        errors.append("Укажите ФИО длиной от 2 до 120 символов.")
    if not EMAIL_RE.match(email):
        errors.append("Укажите корректный адрес электронной почты.")
    if role not in ("student", "tutor"):
        errors.append("Выберите корректную роль: ученик или репетитор.")
    if len(password) < 8:
        errors.append("Пароль должен содержать не менее 8 символов.")
    if password != password_confirm:
        errors.append("Введённые пароли не совпадают.")

    with db_session() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
        if exists:
            errors.append("Пользователь с таким email уже зарегистрирован.")

        if errors:
            for err in errors:
                add_flash(request, err, "error")
            return templates.TemplateResponse(
                request=request,
                name="auth/register.html",
                context=base_context(
                    request,
                    form={"full_name": full_name, "email": email, "city": city, "phone": phone, "role": role},
                ),
                status_code=400,
            )

        cur = conn.execute(
            "INSERT INTO users(email, password_hash, full_name, phone, city, role) VALUES (?, ?, ?, ?, ?, ?)",
            (email, hash_password(password), full_name, phone, city, role),
        )
        user_id = cur.lastrowid
        if role == "tutor":
            conn.execute(
                """
                INSERT INTO tutor_profiles(user_id, headline, education, bio, teaching_format, hourly_rate, trial_price)
                VALUES (?, ?, ?, ?, 'online', 1500, 0)
                """,
                (user_id, "Репетитор", "Высшее образование", "Заполните информацию о себе в личном кабинете."),
            )

    new_sess = {
        "user_id": user_id,
        "csrf": secrets.token_urlsafe(24),
        "flashes": [{"message": "Аккаунт успешно создан! Добро пожаловать в НаставникПро.", "category": "success"}],
    }
    resp = RedirectResponse("/cabinet", status_code=303)
    set_session_cookie(resp, new_sess)
    return resp


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = ""):
    if get_current_user(request):
        return RedirectResponse("/cabinet", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context=base_context(request, email="", next_url=next),
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    csrf_token: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    next_url: str = Form(""),
):
    validate_csrf(request, csrf_token)
    email = email.strip().lower()
    with db_session() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user is None or not verify_password(password, user["password_hash"]) or not user["is_active"]:
        add_flash(request, "Неверный email или пароль.", "error")
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context=base_context(request, email=email, next_url=next_url),
            status_code=401,
        )

    new_sess = {
        "user_id": user["id"],
        "csrf": secrets.token_urlsafe(24),
        "flashes": [{"message": f"С возвращением, {user['full_name']}!", "category": "success"}],
    }
    target = next_url if (next_url.startswith("/") and not next_url.startswith("//")) else "/cabinet"
    resp = RedirectResponse(target, status_code=303)
    set_session_cookie(resp, new_sess)
    return resp


@router.post("/logout")
def logout_submit(request: Request, csrf_token: str = Form("")):
    validate_csrf(request, csrf_token)
    resp = RedirectResponse("/", status_code=303)
    clear_session_cookie(resp)
    return resp
