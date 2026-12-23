from __future__ import annotations

from flask import Blueprint, abort, redirect, request, send_file

from api import SUPPORTED_CURRENCIES, convert_rub_amount
from ..config import BASE_DIR
from ..database import create_notification, db_session
from ..deps import get_current_user, render_page, require_user
from ..security import add_flash, validate_csrf

bp = Blueprint("catalog", __name__)

def _int_form(name: str, default: int = 0) -> int:
    raw = request.form.get(name, "").strip()
    try:
        return int(raw)
    except ValueError:
        return default

@bp.get("/domain")
def domain_page():
    return render_page("domain.html")

@bp.get("/domain/diagram.png")
def domain_diagram():
    return send_file(BASE_DIR / "StarUML.png")

@bp.route("/", methods=["GET"])
def home_page():
    with db_session() as conn:
        subjects = conn.execute(
            """
            SELECT s.*, COUNT(DISTINCT ts.tutor_id) AS tutors_count
            FROM subjects s
            LEFT JOIN tutor_subjects ts ON ts.subject_id = s.id
            WHERE s.is_active = 1
            GROUP BY s.id
            ORDER BY tutors_count DESC, s.name
            LIMIT 8
            """
        ).fetchall()

        top_tutors = conn.execute(
            """
            SELECT u.id, u.full_name, u.city, tp.headline, tp.education,
                   tp.experience_years, tp.teaching_format, tp.hourly_rate,
                   tp.trial_price, tp.is_verified,
                   COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
                   COUNT(DISTINCT r.id) AS reviews_count,
                   GROUP_CONCAT(DISTINCT s.name) AS subject_names
            FROM users u
            JOIN tutor_profiles tp ON tp.user_id = u.id
            LEFT JOIN tutor_subjects ts ON ts.tutor_id = u.id
            LEFT JOIN subjects s ON s.id = ts.subject_id
            LEFT JOIN reviews r ON r.tutor_id = u.id
            WHERE u.role = 'tutor' AND u.is_active = 1
            GROUP BY u.id
            ORDER BY tp.is_verified DESC, avg_rating DESC, tp.experience_years DESC
            LIMIT 6
            """
        ).fetchall()

        recent_requests = conn.execute(
            """
            SELECT lr.*, s.name AS subject_name, u.full_name AS student_name, u.city AS student_city,
                   (SELECT COUNT(*) FROM tutor_offers o WHERE o.request_id = lr.id) AS offers_count
            FROM learning_requests lr
            JOIN subjects s ON s.id = lr.subject_id
            JOIN users u ON u.id = lr.student_id
            WHERE lr.status = 'open'
            ORDER BY lr.created_at DESC
            LIMIT 4
            """
        ).fetchall()

        stats = {
            "tutors": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'tutor' AND is_active = 1").fetchone()[0],
            "subjects": conn.execute("SELECT COUNT(*) FROM subjects WHERE is_active = 1").fetchone()[0],
            "lessons": conn.execute("SELECT COUNT(*) FROM lessons WHERE status = 'completed'").fetchone()[0],
            "avg_rating": conn.execute("SELECT COALESCE(ROUND(AVG(rating), 1), 5.0) FROM reviews").fetchone()[0],
        }

    return render_page(
        "home.html",
        subjects=subjects,
        top_tutors=top_tutors,
        recent_requests=recent_requests,
        stats=stats,
    )

@bp.route("/tutors", methods=["GET"])
def tutors_catalog():
    subject_id = request.args.get("subject_id", "")
    teaching_format = request.args.get("teaching_format", "")
    max_rate = request.args.get("max_rate", "")
    verified = request.args.get("verified", "")
    q = request.args.get("q", "")
    sort = request.args.get("sort", "rating")

    sql = """
        SELECT u.id, u.full_name, u.city, tp.headline, tp.education, tp.degree_info,
               tp.experience_years, tp.teaching_format, tp.hourly_rate,
               tp.trial_price, tp.is_verified,
               COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
               COUNT(DISTINCT r.id) AS reviews_count,
               GROUP_CONCAT(DISTINCT s.name) AS subject_names
        FROM users u
        JOIN tutor_profiles tp ON tp.user_id = u.id
        LEFT JOIN tutor_subjects ts ON ts.tutor_id = u.id
        LEFT JOIN subjects s ON s.id = ts.subject_id
        LEFT JOIN reviews r ON r.tutor_id = u.id
        WHERE u.role = 'tutor' AND u.is_active = 1
    """
    params: list = []
    parsed_subject = int(subject_id) if subject_id.isdigit() else None
    parsed_max_rate = int(max_rate) if max_rate.isdigit() else None

    if parsed_subject:
        sql += " AND EXISTS (SELECT 1 FROM tutor_subjects ts2 WHERE ts2.tutor_id = u.id AND ts2.subject_id = ?)"
        params.append(parsed_subject)
    if teaching_format in ("online", "offline"):
        sql += " AND (tp.teaching_format = ? OR tp.teaching_format = 'both')"
        params.append(teaching_format)
    if parsed_max_rate:
        sql += " AND tp.hourly_rate <= ?"
        params.append(parsed_max_rate)
    if verified == "1":
        sql += " AND tp.is_verified = 1"
    if q.strip():
        like = f"%{q.strip()}%"
        sql += " AND (u.full_name LIKE ? OR tp.headline LIKE ? OR tp.education LIKE ? OR tp.bio LIKE ?)"
        params.extend([like, like, like, like])

    order_map = {
        "rating": "tp.is_verified DESC, avg_rating DESC, reviews_count DESC",
        "price_asc": "tp.hourly_rate ASC, avg_rating DESC",
        "price_desc": "tp.hourly_rate DESC, avg_rating DESC",
        "experience": "tp.experience_years DESC, avg_rating DESC",
    }
    sql += f" GROUP BY u.id ORDER BY {order_map.get(sort, order_map['rating'])}"

    with db_session() as conn:
        tutors = conn.execute(sql, params).fetchall()
        subjects = conn.execute("SELECT * FROM subjects WHERE is_active = 1 ORDER BY name").fetchall()

    return render_page(
        "catalog/tutors.html",
        tutors=tutors,
        subjects=subjects,
        filters={
            "subject_id": parsed_subject,
            "teaching_format": teaching_format,
            "max_rate": max_rate,
            "verified": verified,
            "q": q,
            "sort": sort,
        },
    )

@bp.route("/tutors/<int:tutor_id>", methods=["GET"])
def tutor_detail(tutor_id: int):
    currency = request.args.get("currency", "")
    api_mode = request.args.get("api_mode", "")
    user = get_current_user()
    with db_session() as conn:
        tutor = conn.execute(
            """
            SELECT u.id, u.full_name, u.city, u.created_at, tp.*,
                   COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating,
                   COALESCE(ROUND(AVG(r.clarity_score), 1), 0) AS avg_clarity,
                   COUNT(DISTINCT r.id) AS reviews_count
            FROM users u
            JOIN tutor_profiles tp ON tp.user_id = u.id
            LEFT JOIN reviews r ON r.tutor_id = u.id
            WHERE u.id = ? AND u.role = 'tutor' AND u.is_active = 1
            GROUP BY u.id
            """,
            (tutor_id,),
        ).fetchone()
        if not tutor:
            abort(404, description="Профиль репетитора не найден.")

        tutor_subjects = conn.execute(
            """
            SELECT ts.*, s.name AS subject_name, s.direction
            FROM tutor_subjects ts
            JOIN subjects s ON s.id = ts.subject_id
            WHERE ts.tutor_id = ?
            ORDER BY s.name, ts.rate_per_hour
            """,
            (tutor_id,),
        ).fetchall()

        slots = conn.execute(
            """
            SELECT * FROM availability_slots
            WHERE tutor_id = ? AND is_available = 1
            ORDER BY day_of_week, start_time
            """,
            (tutor_id,),
        ).fetchall()

        reviews = conn.execute(
            """
            SELECT r.*, u.full_name AS student_name, s.name AS subject_name
            FROM reviews r
            JOIN users u ON u.id = r.student_id
            JOIN lessons l ON l.id = r.lesson_id
            JOIN subjects s ON s.id = l.subject_id
            WHERE r.tutor_id = ?
            ORDER BY r.created_at DESC
            """,
            (tutor_id,),
        ).fetchall()

        is_saved = False
        if user and user["role"] == "student":
            is_saved = (
                conn.execute(
                    "SELECT 1 FROM saved_tutors WHERE student_id = ? AND tutor_id = ?",
                    (user["id"], tutor_id),
                ).fetchone()
                is not None
            )

    selected_currency = currency.strip().upper()
    currency_result = None
    if selected_currency:
        currency_result = convert_rub_amount(
            tutor["hourly_rate"],
            selected_currency,
            mode=api_mode.strip() or None,
        )

    return render_page(
        "catalog/tutor_detail.html",
        tutor=tutor,
        tutor_subjects=tutor_subjects,
        slots=slots,
        reviews=reviews,
        is_saved=is_saved,
        currency_result=currency_result,
        selected_currency=selected_currency or "USD",
        supported_currencies=SUPPORTED_CURRENCIES,
    )

@bp.route("/tutors/<int:tutor_id>/book", methods=["POST"])
def book_lesson(tutor_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("student",))
    if user["id"] == tutor_id:
        abort(403, description="Нельзя записаться на занятие к самому себе.")

    subject_id = _int_form("subject_id", 0)
    scheduled_date = request.form.get("scheduled_date", "").strip()
    scheduled_time = request.form.get("scheduled_time", "").strip()
    duration_min = _int_form("duration_min", 60)
    format_type = request.form.get("format_type", "online")
    is_trial = request.form.get("is_trial", "0")
    comment = request.form.get("comment", "").strip()

    with db_session() as conn:
        tutor = conn.execute(
            "SELECT tp.*, u.full_name FROM tutor_profiles tp JOIN users u ON u.id = tp.user_id WHERE tp.user_id = ?",
            (tutor_id,),
        ).fetchone()
        if not tutor:
            abort(404, description="Репетитор не найден.")

        ts = conn.execute(
            "SELECT rate_per_hour FROM tutor_subjects WHERE tutor_id = ? AND subject_id = ? ORDER BY rate_per_hour LIMIT 1",
            (tutor_id, subject_id),
        ).fetchone()
        base_rate = ts["rate_per_hour"] if ts else tutor["hourly_rate"]
        trial_flag = 1 if is_trial == "1" else 0
        final_price = tutor["trial_price"] if trial_flag else int(round(base_rate * (duration_min / 60)))
        meeting = "Онлайн-комната НаставникПро" if format_type == "online" else f"Очно ({user['city']})"

        cur = conn.execute(
            """
            INSERT INTO lessons(
                student_id, tutor_id, subject_id, scheduled_date, scheduled_time,
                duration_min, format_type, meeting_place, price, is_trial, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled')
            """,
            (
                user["id"],
                tutor_id,
                subject_id,
                scheduled_date,
                scheduled_time,
                duration_min if duration_min in (45, 60, 90, 120) else 60,
                format_type if format_type in ("online", "offline") else "online",
                meeting,
                final_price,
                trial_flag,
            ),
        )
        lesson_id = cur.lastrowid
        if comment:
            conn.execute(
                "INSERT INTO lesson_messages(lesson_id, sender_id, body) VALUES (?, ?, ?)",
                (lesson_id, user["id"], comment[:3000]),
            )
        create_notification(
            conn,
            tutor_id,
            "Новая запись на занятие",
            f"Ученик {user['full_name']} записался на {scheduled_date} в {scheduled_time}.",
            f"/lessons/{lesson_id}",
        )

    add_flash("Занятие успешно забронировано! Репетитор получил уведомление.", "success")
    return redirect(f"/lessons/{lesson_id}", code=303)

@bp.route("/tutors/<int:tutor_id>/favorite", methods=["POST"])
def toggle_favorite(tutor_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("student",))
    with db_session() as conn:
        exists = conn.execute(
            "SELECT 1 FROM saved_tutors WHERE student_id = ? AND tutor_id = ?",
            (user["id"], tutor_id),
        ).fetchone()
        if exists:
            conn.execute(
                "DELETE FROM saved_tutors WHERE student_id = ? AND tutor_id = ?",
                (user["id"], tutor_id),
            )
            add_flash("Репетитор удалён из избранного.", "info")
        else:
            conn.execute(
                "INSERT INTO saved_tutors(student_id, tutor_id) VALUES (?, ?)",
                (user["id"], tutor_id),
            )
            add_flash("Репетитор добавлен в избранное.", "success")
    return redirect(f"/tutors/{tutor_id}", code=303)

@bp.route("/requests", methods=["GET"])
def learning_requests_list():
    subject_id = request.args.get("subject_id", "")
    goal = request.args.get("goal", "")
    sql = """
        SELECT lr.*, s.name AS subject_name, u.full_name AS student_name, u.city AS student_city,
               (SELECT COUNT(*) FROM tutor_offers o WHERE o.request_id = lr.id) AS offers_count
        FROM learning_requests lr
        JOIN subjects s ON s.id = lr.subject_id
        JOIN users u ON u.id = lr.student_id
        WHERE lr.status = 'open'
    """
    params: list = []
    parsed_subject = int(subject_id) if subject_id.isdigit() else None
    if parsed_subject:
        sql += " AND lr.subject_id = ?"
        params.append(parsed_subject)
    if goal.strip():
        sql += " AND lr.goal = ?"
        params.append(goal.strip())
    sql += " ORDER BY lr.created_at DESC"

    with db_session() as conn:
        items = conn.execute(sql, params).fetchall()
        subjects = conn.execute("SELECT * FROM subjects WHERE is_active = 1 ORDER BY name").fetchall()

    return render_page(
        "catalog/requests.html",
        requests_list=items,
        subjects=subjects,
        filters={"subject_id": parsed_subject, "goal": goal},
    )

@bp.route("/requests/new", methods=["GET"])
def new_request_page():
    require_user(roles=("student",))
    with db_session() as conn:
        subjects = conn.execute("SELECT * FROM subjects WHERE is_active = 1 ORDER BY name").fetchall()
    return render_page("catalog/request_form.html", subjects=subjects, form={})

@bp.route("/requests/new", methods=["POST"])
def new_request_submit():
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("student",))
    subject_id = _int_form("subject_id", 0)
    title = request.form.get("title", "").strip()
    goal = request.form.get("goal", "Подготовка к ЕГЭ")
    preferred_format = request.form.get("preferred_format", "online")
    budget_per_hour = _int_form("budget_per_hour", 1500)
    schedule_note = request.form.get("schedule_note", "").strip()
    details = request.form.get("details", "").strip()

    if len(title) < 5 or len(details) < 15:
        add_flash("Укажите заголовок (от 5 символов) и подробности запроса (от 15 символов).", "error")
        with db_session() as conn:
            subjects = conn.execute("SELECT * FROM subjects WHERE is_active = 1 ORDER BY name").fetchall()
        return render_page(
            "catalog/request_form.html",
            400,
            subjects=subjects,
            form={
                "subject_id": subject_id,
                "title": title,
                "goal": goal,
                "preferred_format": preferred_format,
                "budget_per_hour": budget_per_hour,
                "schedule_note": schedule_note,
                "details": details,
            },
        )

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO learning_requests(
                student_id, subject_id, title, goal, preferred_format,
                budget_per_hour, schedule_note, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user["id"], subject_id, title, goal, preferred_format, budget_per_hour, schedule_note, details),
        )
        req_id = cur.lastrowid

    add_flash("Учебная заявка опубликована! Репетиторы скоро отправят предложения.", "success")
    return redirect(f"/requests/{req_id}", code=303)

@bp.route("/requests/<int:req_id>", methods=["GET"])
def request_detail(req_id: int):
    user = get_current_user()
    with db_session() as conn:
        req = conn.execute(
            """
            SELECT lr.*, s.name AS subject_name, u.full_name AS student_name, u.city AS student_city
            FROM learning_requests lr
            JOIN subjects s ON s.id = lr.subject_id
            JOIN users u ON u.id = lr.student_id
            WHERE lr.id = ?
            """,
            (req_id,),
        ).fetchone()
        if not req:
            abort(404, description="Учебная заявка не найдена.")

        offers = conn.execute(
            """
            SELECT o.*, u.full_name AS tutor_name, tp.headline, tp.experience_years, tp.is_verified,
                   COALESCE(ROUND(AVG(r.rating), 1), 0) AS avg_rating
            FROM tutor_offers o
            JOIN users u ON u.id = o.tutor_id
            JOIN tutor_profiles tp ON tp.user_id = o.tutor_id
            LEFT JOIN reviews r ON r.tutor_id = o.tutor_id
            WHERE o.request_id = ?
            GROUP BY o.id
            ORDER BY o.created_at DESC
            """,
            (req_id,),
        ).fetchall()

        already_offered = False
        if user and user["role"] == "tutor":
            already_offered = any(o["tutor_id"] == user["id"] for o in offers)

    return render_page("catalog/request_detail.html", lr=req, offers=offers, already_offered=already_offered)

@bp.route("/requests/<int:req_id>/offer", methods=["POST"])
def submit_offer(req_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("tutor",))
    proposed_rate = _int_form("proposed_rate", 1500)
    study_plan = request.form.get("study_plan", "").strip()
    if len(study_plan) < 15:
        add_flash("Опишите предлагаемый план обучения (не менее 15 символов).", "error")
        return redirect(f"/requests/{req_id}", code=303)

    with db_session() as conn:
        req = conn.execute("SELECT * FROM learning_requests WHERE id = ?", (req_id,)).fetchone()
        if not req or req["status"] != "open":
            abort(400, description="Заявка уже закрыта или не найдена.")
        exists = conn.execute(
            "SELECT 1 FROM tutor_offers WHERE request_id = ? AND tutor_id = ?",
            (req_id, user["id"]),
        ).fetchone()
        if exists:
            add_flash("Вы уже отправляли предложение по этой заявке.", "info")
            return redirect(f"/requests/{req_id}", code=303)

        conn.execute(
            "INSERT INTO tutor_offers(request_id, tutor_id, proposed_rate, study_plan) VALUES (?, ?, ?, ?)",
            (req_id, user["id"], proposed_rate, study_plan),
        )
        create_notification(
            conn,
            req["student_id"],
            "Новое предложение от репетитора",
            f"Репетитор {user['full_name']} откликнулся на заявку «{req['title']}» ({proposed_rate} ₽/ч).",
            f"/requests/{req_id}",
        )

    add_flash("Предложение отправлено ученику!", "success")
    return redirect(f"/requests/{req_id}", code=303)

@bp.route("/requests/<int:req_id>/offers/<int:offer_id>/accept", methods=["POST"])
def accept_offer(req_id: int, offer_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    user = require_user(roles=("student",))
    scheduled_date = request.form.get("scheduled_date", "2026-12-20")
    scheduled_time = request.form.get("scheduled_time", "18:00")

    with db_session() as conn:
        req = conn.execute("SELECT * FROM learning_requests WHERE id = ?", (req_id,)).fetchone()
        if not req or req["student_id"] != user["id"]:
            abort(403, description="Вы не являетесь автором этой заявки.")
        if req["status"] != "open":
            add_flash("По этой заявке репетитор уже выбран.", "info")
            return redirect(f"/requests/{req_id}", code=303)

        offer = conn.execute(
            "SELECT * FROM tutor_offers WHERE id = ? AND request_id = ?",
            (offer_id, req_id),
        ).fetchone()
        if not offer:
            abort(404, description="Предложение не найдено.")

        conn.execute("UPDATE tutor_offers SET status = 'accepted' WHERE id = ?", (offer_id,))
        conn.execute("UPDATE tutor_offers SET status = 'declined' WHERE request_id = ? AND id <> ?", (req_id, offer_id))
        conn.execute("UPDATE learning_requests SET status = 'matched' WHERE id = ?", (req_id,))

        fmt = "offline" if req["preferred_format"] == "offline" else "online"
        cur = conn.execute(
            """
            INSERT INTO lessons(
                student_id, tutor_id, subject_id, request_id, scheduled_date, scheduled_time,
                duration_min, format_type, meeting_place, price, is_trial, status
            ) VALUES (?, ?, ?, ?, ?, ?, 60, ?, ?, ?, 1, 'confirmed')
            """,
            (
                user["id"],
                offer["tutor_id"],
                req["subject_id"],
                req_id,
                scheduled_date,
                scheduled_time,
                fmt,
                "Онлайн-комната НаставникПро" if fmt == "online" else f"Очно ({user['city']})",
                offer["proposed_rate"],
            ),
        )
        lesson_id = cur.lastrowid
        create_notification(
            conn,
            offer["tutor_id"],
            "Ваше предложение принято!",
            f"Ученик {user['full_name']} выбрал вас по заявке «{req['title']}». Первое занятие назначено.",
            f"/lessons/{lesson_id}",
        )

    add_flash("Репетитор выбран! Первое занятие создано в вашем расписании.", "success")
    return redirect(f"/lessons/{lesson_id}", code=303)
