"""Панель администратора: аналитика, верификация репетиторов и управление предметами."""
from __future__ import annotations

import re

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..database import create_notification, db_session
from ..deps import base_context, require_user, templates
from ..security import add_flash, validate_csrf

router = APIRouter(prefix="/admin")


@router.get("", response_class=HTMLResponse)
def admin_dashboard(request: Request):
    require_user(request, roles=("admin",))
    with db_session() as conn:
        metrics = {
            "users_total": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "tutors_total": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'tutor'").fetchone()[0],
            "tutors_verified": conn.execute("SELECT COUNT(*) FROM tutor_profiles WHERE is_verified = 1").fetchone()[0],
            "students_total": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'student'").fetchone()[0],
            "lessons_total": conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0],
            "lessons_completed": conn.execute("SELECT COUNT(*) FROM lessons WHERE status = 'completed'").fetchone()[0],
            "requests_open": conn.execute("SELECT COUNT(*) FROM learning_requests WHERE status = 'open'").fetchone()[0],
        }
        tutors = conn.execute(
            """
            SELECT u.id, u.full_name, u.email, u.city, u.is_active,
                   tp.education, tp.experience_years, tp.hourly_rate, tp.is_verified
            FROM users u
            JOIN tutor_profiles tp ON tp.user_id = u.id
            ORDER BY tp.is_verified ASC, u.created_at DESC
            """
        ).fetchall()
        subjects = conn.execute("SELECT * FROM subjects ORDER BY direction, name").fetchall()

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context=base_context(request, metrics=metrics, tutors=tutors, subjects=subjects),
    )


@router.post("/tutors/{tutor_id}/verify")
def toggle_verify_tutor(request: Request, tutor_id: int, csrf_token: str = Form("")):
    validate_csrf(request, csrf_token)
    require_user(request, roles=("admin",))
    with db_session() as conn:
        row = conn.execute("SELECT is_verified FROM tutor_profiles WHERE user_id = ?", (tutor_id,)).fetchone()
        if row:
            new_val = 0 if row["is_verified"] else 1
            conn.execute("UPDATE tutor_profiles SET is_verified = ? WHERE user_id = ?", (new_val, tutor_id))
            if new_val:
                create_notification(
                    conn,
                    tutor_id,
                    "Профиль верифицирован",
                    "Администратор подтвердил ваш диплом. Значок верификации отображается в каталоге.",
                    "/cabinet",
                )
            add_flash(request, "Статус верификации репетитора обновлён.", "success")
    return RedirectResponse("/admin", status_code=303)


@router.post("/subjects/add")
def admin_add_subject(
    request: Request,
    csrf_token: str = Form(""),
    name: str = Form(""),
    direction: str = Form("Школьная программа"),
    description: str = Form(""),
):
    validate_csrf(request, csrf_token)
    require_user(request, roles=("admin",))
    name = name.strip()
    if len(name) < 2:
        add_flash(request, "Укажите название предмета.", "error")
        return RedirectResponse("/admin", status_code=303)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower().encode("ascii", "ignore").decode()) or f"subj-{abs(hash(name)) % 10000}"
    with db_session() as conn:
        try:
            conn.execute(
                "INSERT INTO subjects(name, slug, direction, description) VALUES (?, ?, ?, ?)",
                (name, slug, direction, description.strip()),
            )
            add_flash(request, f"Предмет «{name}» добавлен в справочник.", "success")
        except Exception:
            add_flash(request, "Такой предмет уже существует.", "error")
    return RedirectResponse("/admin", status_code=303)
