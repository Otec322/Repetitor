from __future__ import annotations

import re
import secrets

from flask import Blueprint, g, redirect, request

from ..database import db_session
from ..deps import get_current_user, render_page
from ..security import (
    add_flash,
    clear_session_cookie,
    hash_password,
    set_session_cookie,
    validate_csrf,
    verify_password,
)

bp = Blueprint("auth", __name__)
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

@bp.route("/register", methods=["GET"])
def register_page():
    if get_current_user():
        return redirect("/cabinet", code=303)
    return render_page("auth/register.html", form={})

@bp.route("/register", methods=["POST"])
def register_submit():
    validate_csrf(request.form.get("csrf_token", ""))
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    city = request.form.get("city", "Москва").strip() or "Москва"
    phone = request.form.get("phone", "").strip()
    role = request.form.get("role", "student")
    password = request.form.get("password", "")
    password_confirm = request.form.get("password_confirm", "")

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
                add_flash(err, "error")
            return render_page(
                "auth/register.html",
                400,
                form={"full_name": full_name, "email": email, "city": city, "phone": phone, "role": role},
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
    resp = redirect("/cabinet", code=303)
    set_session_cookie(resp, new_sess)
    g.session_override = True
    return resp

@bp.route("/login", methods=["GET"])
def login_page():
    if get_current_user():
        return redirect("/cabinet", code=303)
    return render_page("auth/login.html", email="", next_url=request.args.get("next", ""))

@bp.route("/login", methods=["POST"])
def login_submit():
    validate_csrf(request.form.get("csrf_token", ""))
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    next_url = request.form.get("next_url", "")
    with db_session() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user is None or not verify_password(password, user["password_hash"]) or not user["is_active"]:
        add_flash("Неверный email или пароль.", "error")
        return render_page("auth/login.html", 401, email=email, next_url=next_url)

    new_sess = {
        "user_id": user["id"],
        "csrf": secrets.token_urlsafe(24),
        "flashes": [{"message": f"С возвращением, {user['full_name']}!", "category": "success"}],
    }
    target = next_url if (next_url.startswith("/") and not next_url.startswith("//")) else "/cabinet"
    resp = redirect(target, code=303)
    set_session_cookie(resp, new_sess)
    g.session_override = True
    return resp

@bp.route("/logout", methods=["POST"])
def logout_submit():
    validate_csrf(request.form.get("csrf_token", ""))
    resp = redirect("/", code=303)
    clear_session_cookie(resp)
    g.session_override = True
    return resp
