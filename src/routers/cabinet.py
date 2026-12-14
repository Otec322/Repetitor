"""Личный кабинет ученика и репетитора, управление занятиями, расписанием и отзывами."""
from __future__ import annotations

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..database import create_notification, db_session
from ..deps import base_context, require_user, templates
from ..security import add_flash, validate_csrf

router = APIRouter()


@router.get("/cabinet", response_class=HTMLResponse)
def cabinet_dashboard(request: Request):
    user = require_user(request)
    if user["role"] == "admin":
        return RedirectResponse("/admin", status_code=303)

    with db_session() as conn:
        if user["role"] == "student":
            lessons = conn.execute(
                """
                SELECT l.*, u.full_name AS tutor_name, s.name AS subject_name,
                       (SELECT COUNT(*) FROM reviews r WHERE r.lesson_id = l.id) AS has_review
                FROM lessons l
                JOIN users u ON u.id = l.tutor_id
                JOIN subjects s ON s.id = l.subject_id
                WHERE l.student_id = ?
                ORDER BY l.scheduled_date DESC, l.scheduled_time DESC
                """,
                (user["id"],),
            ).fetchall()
            my_requests = conn.execute(
                """
                SELECT lr.*, s.name AS subject_name,
                       (SELECT COUNT(*) FROM tutor_offers o WHERE o.request_id = lr.id) AS offers_count
                FROM learning_requests lr
                JOIN subjects s ON s.id = lr.subject_id
                WHERE lr.student_id = ?
                ORDER BY lr.created_at DESC
                """,
                (user["id"],),
            ).fetchall()
            favorites_count = conn.execute(
                "SELECT COUNT(*) FROM saved_tutors WHERE student_id = ?", (user["id"],)
            ).fetchone()[0]
            return templates.TemplateResponse(
                request=request,
                name="cabinet/student_dashboard.html",
                context=base_context(
                    request,
                    lessons=lessons,
                    my_requests=my_requests,
                    favorites_count=favorites_count,
                ),
            )

        # Кабинет репетитора
        profile = conn.execute(
            "SELECT * FROM tutor_profiles WHERE user_id = ?", (user["id"],)
        ).fetchone()
        lessons = conn.execute(
            """
            SELECT l.*, u.full_name AS student_name, s.name AS subject_name
            FROM lessons l
            JOIN users u ON u.id = l.student_id
            JOIN subjects s ON s.id = l.subject_id
            WHERE l.tutor_id = ?
            ORDER BY l.scheduled_date DESC, l.scheduled_time DESC
            """,
            (user["id"],),
        ).fetchall()
        slots = conn.execute(
            "SELECT * FROM availability_slots WHERE tutor_id = ? ORDER BY day_of_week, start_time",
            (user["id"],),
        ).fetchall()
        my_subjects = conn.execute(
            """
            SELECT ts.*, s.name AS subject_name
            FROM tutor_subjects ts
            JOIN subjects s ON s.id = ts.subject_id
            WHERE ts.tutor_id = ?
            ORDER BY s.name
            """,
            (user["id"],),
        ).fetchall()
        all_subjects = conn.execute("SELECT * FROM subjects WHERE is_active = 1 ORDER BY name").fetchall()
        stats = conn.execute(
            """
            SELECT COALESCE(ROUND(AVG(rating), 1), 0) AS avg_rating, COUNT(*) AS reviews_count
            FROM reviews WHERE tutor_id = ?
            """,
            (user["id"],),
        ).fetchone()

        return templates.TemplateResponse(
            request=request,
            name="cabinet/tutor_dashboard.html",
            context=base_context(
                request,
                profile=profile,
                lessons=lessons,
                slots=slots,
                my_subjects=my_subjects,
                all_subjects=all_subjects,
                tutor_stats=stats,
            ),
        )


@router.get("/cabinet/profile", response_class=HTMLResponse)
def tutor_profile_edit_page(request: Request):
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        profile = conn.execute("SELECT * FROM tutor_profiles WHERE user_id = ?", (user["id"],)).fetchone()
    return templates.TemplateResponse(
        request=request,
        name="cabinet/tutor_profile_edit.html",
        context=base_context(request, profile=profile),
    )


@router.post("/cabinet/profile")
def tutor_profile_edit_submit(
    request: Request,
    csrf_token: str = Form(""),
    headline: str = Form(""),
    education: str = Form(""),
    degree_info: str = Form(""),
    bio: str = Form(""),
    experience_years: int = Form(0),
    teaching_format: str = Form("online"),
    hourly_rate: int = Form(1500),
    trial_price: int = Form(0),
    city: str = Form("Москва"),
):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        conn.execute("UPDATE users SET city = ? WHERE id = ?", (city.strip() or "Москва", user["id"]))
        conn.execute(
            """
            UPDATE tutor_profiles
            SET headline = ?, education = ?, degree_info = ?, bio = ?,
                experience_years = ?, teaching_format = ?, hourly_rate = ?,
                trial_price = ?, updated_at = datetime('now')
            WHERE user_id = ?
            """,
            (
                headline.strip(),
                education.strip(),
                degree_info.strip(),
                bio.strip(),
                max(0, min(55, experience_years)),
                teaching_format if teaching_format in ("online", "offline", "both") else "online",
                max(300, min(25000, hourly_rate)),
                max(0, trial_price),
                user["id"],
            ),
        )
    add_flash(request, "Анкета репетитора обновлена.", "success")
    return RedirectResponse("/cabinet", status_code=303)


@router.post("/cabinet/subjects/add")
def add_tutor_subject(
    request: Request,
    csrf_token: str = Form(""),
    subject_id: int = Form(...),
    level_label: str = Form("10–11 класс / ЕГЭ"),
    rate_per_hour: int = Form(1500),
):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO tutor_subjects(tutor_id, subject_id, level_label, rate_per_hour)
            VALUES (?, ?, ?, ?)
            """,
            (user["id"], subject_id, level_label, max(300, min(25000, rate_per_hour))),
        )
    add_flash(request, "Предмет добавлен в ваш профиль.", "success")
    return RedirectResponse("/cabinet", status_code=303)


@router.post("/cabinet/subjects/{item_id}/delete")
def delete_tutor_subject(request: Request, item_id: int, csrf_token: str = Form("")):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        conn.execute("DELETE FROM tutor_subjects WHERE id = ? AND tutor_id = ?", (item_id, user["id"]))
    add_flash(request, "Предмет удалён из профиля.", "info")
    return RedirectResponse("/cabinet", status_code=303)


@router.post("/cabinet/slots/add")
def add_availability_slot(
    request: Request,
    csrf_token: str = Form(""),
    day_of_week: int = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    format_type: str = Form("online"),
):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO availability_slots(tutor_id, day_of_week, start_time, end_time, format_type, is_available)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (user["id"], day_of_week, start_time.strip(), end_time.strip(), format_type),
        )
    add_flash(request, "Слот расписания добавлен.", "success")
    return RedirectResponse("/cabinet", status_code=303)


@router.post("/cabinet/slots/{slot_id}/delete")
def delete_availability_slot(request: Request, slot_id: int, csrf_token: str = Form("")):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("tutor",))
    with db_session() as conn:
        conn.execute("DELETE FROM availability_slots WHERE id = ? AND tutor_id = ?", (slot_id, user["id"]))
    add_flash(request, "Слот удалён из расписания.", "info")
    return RedirectResponse("/cabinet", status_code=303)


@router.get("/lessons/{lesson_id}", response_class=HTMLResponse)
def lesson_detail(request: Request, lesson_id: int):
    user = require_user(request)
    with db_session() as conn:
        lesson = conn.execute(
            """
            SELECT l.*, s.name AS subject_name,
                   st.full_name AS student_name, st.city AS student_city,
                   tu.full_name AS tutor_name, tp.headline AS tutor_headline
            FROM lessons l
            JOIN subjects s ON s.id = l.subject_id
            JOIN users st ON st.id = l.student_id
            JOIN users tu ON tu.id = l.tutor_id
            JOIN tutor_profiles tp ON tp.user_id = l.tutor_id
            WHERE l.id = ?
            """,
            (lesson_id,),
        ).fetchone()
        if not lesson:
            raise HTTPException(status_code=404, detail="Занятие не найдено.")
        if user["role"] != "admin" and user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            raise HTTPException(status_code=403, detail="У вас нет доступа к этому занятию.")

        messages = conn.execute(
            """
            SELECT m.*, u.full_name AS sender_name, u.role AS sender_role
            FROM lesson_messages m
            JOIN users u ON u.id = m.sender_id
            WHERE m.lesson_id = ?
            ORDER BY m.created_at ASC
            """,
            (lesson_id,),
        ).fetchall()

        review = conn.execute("SELECT * FROM reviews WHERE lesson_id = ?", (lesson_id,)).fetchone()

    return templates.TemplateResponse(
        request=request,
        name="cabinet/lesson_detail.html",
        context=base_context(request, lesson=lesson, messages=messages, review=review),
    )


@router.post("/lessons/{lesson_id}/status")
def update_lesson_status(
    request: Request,
    lesson_id: int,
    csrf_token: str = Form(""),
    new_status: str = Form(...),
    homework_note: str = Form(""),
    tutor_summary: str = Form(""),
):
    validate_csrf(request, csrf_token)
    user = require_user(request)
    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson:
            raise HTTPException(status_code=404, detail="Занятие не найдено.")
        if user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            raise HTTPException(status_code=403, detail="Доступ запрещён.")

        if new_status == "confirmed" and user["id"] == lesson["tutor_id"]:
            conn.execute("UPDATE lessons SET status = 'confirmed' WHERE id = ?", (lesson_id,))
            create_notification(conn, lesson["student_id"], "Занятие подтверждено", f"Репетитор подтвердил урок #{lesson_id}.", f"/lessons/{lesson_id}")
        elif new_status == "completed" and user["id"] == lesson["tutor_id"]:
            conn.execute(
                "UPDATE lessons SET status = 'completed', homework_note = ?, tutor_summary = ? WHERE id = ?",
                (homework_note.strip(), tutor_summary.strip(), lesson_id),
            )
            create_notification(
                conn,
                lesson["student_id"],
                "Занятие завершено — оставьте отзыв",
                f"Урок #{lesson_id} отмечен как проведённый. Вы можете оценить репетитора.",
                f"/lessons/{lesson_id}",
            )
        elif new_status == "cancelled" and lesson["status"] in ("scheduled", "confirmed"):
            conn.execute("UPDATE lessons SET status = 'cancelled' WHERE id = ?", (lesson_id,))
            other = lesson["tutor_id"] if user["id"] == lesson["student_id"] else lesson["student_id"]
            create_notification(conn, other, "Занятие отменено", f"Урок #{lesson_id} был отменён.", f"/lessons/{lesson_id}")
        else:
            raise HTTPException(status_code=400, detail="Недопустимый переход статуса занятия.")

    add_flash(request, "Статус занятия обновлён.", "success")
    return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)


@router.post("/lessons/{lesson_id}/message")
def post_lesson_message(
    request: Request,
    lesson_id: int,
    csrf_token: str = Form(""),
    body: str = Form(""),
):
    validate_csrf(request, csrf_token)
    user = require_user(request)
    body = body.strip()
    if not body:
        return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)
    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson or user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            raise HTTPException(status_code=403, detail="Доступ запрещён.")
        conn.execute(
            "INSERT INTO lesson_messages(lesson_id, sender_id, body) VALUES (?, ?, ?)",
            (lesson_id, user["id"], body[:3000]),
        )
        other = lesson["tutor_id"] if user["id"] == lesson["student_id"] else lesson["student_id"]
        create_notification(
            conn,
            other,
            "Новое сообщение по занятию",
            f"{user['full_name']}: {body[:80]}",
            f"/lessons/{lesson_id}",
        )
    return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)


@router.post("/lessons/{lesson_id}/review")
def submit_review(
    request: Request,
    lesson_id: int,
    csrf_token: str = Form(""),
    rating: int = Form(5),
    clarity_score: int = Form(5),
    comment: str = Form(""),
):
    validate_csrf(request, csrf_token)
    user = require_user(request, roles=("student",))
    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson or lesson["student_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Доступ запрещён.")
        if lesson["status"] != "completed":
            add_flash(request, "Отзыв можно оставить только после завершения занятия.", "error")
            return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)
        exists = conn.execute("SELECT 1 FROM reviews WHERE lesson_id = ?", (lesson_id,)).fetchone()
        if exists:
            add_flash(request, "Вы уже оставили отзыв по этому занятию.", "info")
            return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)

        conn.execute(
            """
            INSERT INTO reviews(lesson_id, student_id, tutor_id, rating, clarity_score, comment)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (lesson_id, user["id"], lesson["tutor_id"], max(1, min(5, rating)), max(1, min(5, clarity_score)), comment.strip()[:1500]),
        )
        create_notification(
            conn,
            lesson["tutor_id"],
            "Новый отзыв от ученика",
            f"Ученик {user['full_name']} поставил оценку {rating}/5.",
            f"/tutors/{lesson['tutor_id']}",
        )
    add_flash(request, "Спасибо! Ваш отзыв опубликован.", "success")
    return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)


@router.get("/cabinet/favorites", response_class=HTMLResponse)
def favorites_page(request: Request):
    user = require_user(request, roles=("student",))
    with db_session() as conn:
        tutors = conn.execute(
            """
            SELECT u.id, u.full_name, u.city, tp.headline, tp.hourly_rate, tp.is_verified,
                   COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
                   COUNT(DISTINCT r.id) AS reviews_count
            FROM saved_tutors st
            JOIN users u ON u.id = st.tutor_id
            JOIN tutor_profiles tp ON tp.user_id = u.id
            LEFT JOIN reviews r ON r.tutor_id = u.id
            WHERE st.student_id = ?
            GROUP BY u.id
            ORDER BY st.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
    return templates.TemplateResponse(
        request=request,
        name="cabinet/favorites.html",
        context=base_context(request, tutors=tutors),
    )


@router.get("/cabinet/notifications", response_class=HTMLResponse)
def notifications_page(request: Request):
    user = require_user(request)
    with db_session() as conn:
        items = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (user["id"],),
        ).fetchall()
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    return templates.TemplateResponse(
        request=request,
        name="cabinet/notifications.html",
        context=base_context(request, items=items),
    )
