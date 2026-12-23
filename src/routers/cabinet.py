from __future__ import annotations

from flask import Blueprint, abort, redirect, request

from ..database import create_notification, db_session
from ..deps import render_page, require_user
from ..security import add_flash, validate_csrf

bp = Blueprint("cabinet", __name__)

def _int_form(name: str, default: int = 0) -> int:
    raw = request.form.get(name, "").strip()
    try:
        return int(raw)
    except ValueError:
        return default

@bp.route("/cabinet", methods=["GET"])
def cabinet_dashboard():
    user = require_user()
    if user["role"] == "admin":
        return redirect("/admin", code=303)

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
            return render_page(
                "cabinet/student_dashboard.html",
                lessons=lessons,
                my_requests=my_requests,
                favorites_count=favorites_count,
            )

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

        return render_page(
            "cabinet/tutor_dashboard.html",
            profile=profile,
            lessons=lessons,
            slots=slots,
            my_subjects=my_subjects,
            all_subjects=all_subjects,
            tutor_stats=stats,
        )

@bp.route("/cabinet/profile", methods=["GET"])
def tutor_profile_edit_page():
    user = require_user(roles=("tutor",))
    with db_session() as conn:
        profile = conn.execute("SELECT * FROM tutor_profiles WHERE user_id = ?", (user["id"],)).fetchone()
    return render_page("cabinet/tutor_profile_edit.html", profile=profile)

@bp.route("/cabinet/profile", methods=["POST"])
def tutor_profile_edit_submit():
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    headline = request.form.get("headline", "").strip()
    education = request.form.get("education", "").strip()
    degree_info = request.form.get("degree_info", "").strip()
    bio = request.form.get("bio", "").strip()
    experience_years = _int_form("experience_years", 0)
    teaching_format = request.form.get("teaching_format", "online")
    hourly_rate = _int_form("hourly_rate", 1500)
    trial_price = _int_form("trial_price", 0)
    city = request.form.get("city", "Москва").strip() or "Москва"

    with db_session() as conn:
        conn.execute("UPDATE users SET city = ? WHERE id = ?", (city, user["id"]))
        conn.execute(
            """
            UPDATE tutor_profiles
            SET headline = ?, education = ?, degree_info = ?, bio = ?,
                experience_years = ?, teaching_format = ?, hourly_rate = ?,
                trial_price = ?, updated_at = datetime('now')
            WHERE user_id = ?
            """,
            (
                headline,
                education,
                degree_info,
                bio,
                max(0, min(55, experience_years)),
                teaching_format if teaching_format in ("online", "offline", "both") else "online",
                max(300, min(25000, hourly_rate)),
                max(0, trial_price),
                user["id"],
            ),
        )
    add_flash("Анкета репетитора обновлена.", "success")
    return redirect("/cabinet", code=303)

@bp.route("/cabinet/subjects/add", methods=["POST"])
def add_tutor_subject():
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    subject_id = _int_form("subject_id", 0)
    level_label = request.form.get("level_label", "10–11 класс / ЕГЭ")
    rate_per_hour = _int_form("rate_per_hour", 1500)
    if subject_id <= 0:
        abort(400, description="Укажите корректный предмет.")
    with db_session() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO tutor_subjects(tutor_id, subject_id, level_label, rate_per_hour)
            VALUES (?, ?, ?, ?)
            """,
            (user["id"], subject_id, level_label, max(300, min(25000, rate_per_hour))),
        )
    add_flash("Предмет добавлен в ваш профиль.", "success")
    return redirect("/cabinet", code=303)

@bp.route("/cabinet/subjects/<int:item_id>/delete", methods=["POST"])
def delete_tutor_subject(item_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    with db_session() as conn:
        conn.execute("DELETE FROM tutor_subjects WHERE id = ? AND tutor_id = ?", (item_id, user["id"]))
    add_flash("Предмет удалён из профиля.", "info")
    return redirect("/cabinet", code=303)

@bp.route("/cabinet/slots/add", methods=["POST"])
def add_availability_slot():
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    day_of_week = _int_form("day_of_week", 1)
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    format_type = request.form.get("format_type", "online")
    with db_session() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO availability_slots(tutor_id, day_of_week, start_time, end_time, format_type, is_available)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (user["id"], day_of_week, start_time, end_time, format_type),
        )
    add_flash("Слот расписания добавлен.", "success")
    return redirect("/cabinet", code=303)

@bp.route("/cabinet/slots/<int:slot_id>/delete", methods=["POST"])
def delete_availability_slot(slot_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    with db_session() as conn:
        conn.execute("DELETE FROM availability_slots WHERE id = ? AND tutor_id = ?", (slot_id, user["id"]))
    add_flash("Слот удалён из расписания.", "info")
    return redirect("/cabinet", code=303)

@bp.route("/lessons/<int:lesson_id>", methods=["GET"])
def lesson_detail(lesson_id: int):
    user = require_user()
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
            abort(404, description="Занятие не найдено.")
        if user["role"] != "admin" and user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            abort(403, description="У вас нет доступа к этому занятию.")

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

    return render_page("cabinet/lesson_detail.html", lesson=lesson, messages=messages, review=review)

@bp.route("/lessons/<int:lesson_id>/status", methods=["POST"])
def update_lesson_status(lesson_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user()
    new_status = request.form.get("new_status", "").strip()
    homework_note = request.form.get("homework_note", "").strip()
    tutor_summary = request.form.get("tutor_summary", "").strip()

    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson:
            abort(404, description="Занятие не найдено.")
        if user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            abort(403, description="Доступ запрещён.")

        if new_status == "confirmed" and user["id"] == lesson["tutor_id"]:
            conn.execute("UPDATE lessons SET status = 'confirmed' WHERE id = ?", (lesson_id,))
            create_notification(conn, lesson["student_id"], "Занятие подтверждено", f"Репетитор подтвердил урок #{lesson_id}.", f"/lessons/{lesson_id}")
        elif new_status == "completed" and user["id"] == lesson["tutor_id"]:
            conn.execute(
                "UPDATE lessons SET status = 'completed', homework_note = ?, tutor_summary = ? WHERE id = ?",
                (homework_note, tutor_summary, lesson_id),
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
            abort(400, description="Недопустимый переход статуса занятия.")

    add_flash("Статус занятия обновлён.", "success")
    return redirect(f"/lessons/{lesson_id}", code=303)

@bp.route("/lessons/<int:lesson_id>/message", methods=["POST"])
def post_lesson_message(lesson_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user()
    body = request.form.get("body", "").strip()
    if not body:
        return redirect(f"/lessons/{lesson_id}", code=303)
    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson or user["id"] not in (lesson["student_id"], lesson["tutor_id"]):
            abort(403, description="Доступ запрещён.")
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
    return redirect(f"/lessons/{lesson_id}", code=303)

@bp.route("/lessons/<int:lesson_id>/review", methods=["POST"])
def submit_review(lesson_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("student",))
    rating = _int_form("rating", 5)
    clarity_score = _int_form("clarity_score", 5)
    comment = request.form.get("comment", "").strip()

    with db_session() as conn:
        lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if not lesson or lesson["student_id"] != user["id"]:
            abort(403, description="Доступ запрещён.")
        if lesson["status"] != "completed":
            add_flash("Отзыв можно оставить только после завершения занятия.", "error")
            return redirect(f"/lessons/{lesson_id}", code=303)
        exists = conn.execute("SELECT 1 FROM reviews WHERE lesson_id = ?", (lesson_id,)).fetchone()
        if exists:
            add_flash("Вы уже оставили отзыв по этому занятию.", "info")
            return redirect(f"/lessons/{lesson_id}", code=303)

        conn.execute(
            """
            INSERT INTO reviews(lesson_id, student_id, tutor_id, rating, clarity_score, comment)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (lesson_id, user["id"], lesson["tutor_id"], max(1, min(5, rating)), max(1, min(5, clarity_score)), comment[:1500]),
        )
        create_notification(
            conn,
            lesson["tutor_id"],
            "Новый отзыв от ученика",
            f"Ученик {user['full_name']} поставил оценку {rating}/5.",
            f"/tutors/{lesson['tutor_id']}",
        )
    add_flash("Спасибо! Ваш отзыв опубликован.", "success")
    return redirect(f"/lessons/{lesson_id}", code=303)

@bp.route("/cabinet/favorites", methods=["GET"])
def favorites_page():
    user = require_user(roles=("student",))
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
    return render_page("cabinet/favorites.html", tutors=tutors)

@bp.route("/cabinet/notifications", methods=["GET"])
def notifications_page():
    user = require_user()
    with db_session() as conn:
        items = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (user["id"],),
        ).fetchall()
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    return render_page("cabinet/notifications.html", items=items)
