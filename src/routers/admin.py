from __future__ import annotations

import csv
import io
import re

from flask import Blueprint, abort, redirect, request, send_file

from .. import queries
from ..database import create_notification, db_session
from ..deps import render_page, require_user
from ..security import add_flash, hash_password, validate_csrf

bp = Blueprint("admin", __name__, url_prefix="/admin")

@bp.route("", methods=["GET"])
@bp.route("/", methods=["GET"])
def admin_dashboard():
    require_user(roles=("admin",))
    active_tab = request.args.get("tab", "overview").strip()
    if active_tab not in ("overview", "users", "subjects", "requests", "lessons", "queries"):
        active_tab = "overview"

    selected_query = request.args.get("query", queries.DEFAULT_QUERY_NAME).strip()
    if selected_query not in queries.QUERY_BY_NAME:
        selected_query = queries.DEFAULT_QUERY_NAME

    with db_session() as conn:
        metrics = {
            "users_total": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "tutors_total": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'tutor'").fetchone()[0],
            "tutors_verified": conn.execute("SELECT COUNT(*) FROM tutor_profiles WHERE is_verified = 1").fetchone()[0],
            "students_total": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'student'").fetchone()[0],
            "lessons_total": conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0],
            "lessons_completed": conn.execute("SELECT COUNT(*) FROM lessons WHERE status = 'completed'").fetchone()[0],
            "requests_open": conn.execute("SELECT COUNT(*) FROM learning_requests WHERE status = 'open'").fetchone()[0],
            "reviews_total": conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0],
            "queries_total": len(queries.QUERY_CATALOG),
        }
        tutors = conn.execute(
            """
            SELECT u.id, u.full_name, u.email, u.city, u.is_active,
                   tp.education, tp.experience_years, tp.hourly_rate, tp.is_verified
            FROM users u
            JOIN tutor_profiles tp ON tp.user_id = u.id
            ORDER BY tp.is_verified ASC, u.id DESC
            """
        ).fetchall()
        users_list = conn.execute(
            "SELECT id, email, full_name, phone, city, role, is_active, created_at FROM users ORDER BY id DESC"
        ).fetchall()
        subjects = conn.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM tutor_subjects ts WHERE ts.subject_id = s.id) AS tutors_cnt,
                   (SELECT COUNT(*) FROM learning_requests lr WHERE lr.subject_id = s.id) AS reqs_cnt
            FROM subjects s ORDER BY s.direction, s.name
            """
        ).fetchall()
        requests_list = conn.execute(
            """
            SELECT lr.*, s.name AS subject_name, u.full_name AS student_name,
                   (SELECT COUNT(*) FROM tutor_offers o WHERE o.request_id = lr.id) AS offers_cnt
            FROM learning_requests lr
            JOIN subjects s ON s.id = lr.subject_id
            JOIN users u ON u.id = lr.student_id
            ORDER BY lr.id DESC
            """
        ).fetchall()
        lessons_list = conn.execute(
            """
            SELECT l.*, s.name AS subject_name, us.full_name AS student_name, ut.full_name AS tutor_name
            FROM lessons l
            JOIN subjects s ON s.id = l.subject_id
            JOIN users us ON us.id = l.student_id
            JOIN users ut ON ut.id = l.tutor_id
            ORDER BY l.scheduled_date DESC, l.id DESC
            """
        ).fetchall()
        reviews_list = conn.execute(
            """
            SELECT r.*, us.full_name AS student_name, ut.full_name AS tutor_name
            FROM reviews r
            JOIN users us ON us.id = r.student_id
            JOIN users ut ON ut.id = r.tutor_id
            ORDER BY r.id DESC
            """
        ).fetchall()
        query_result = queries.run_named_query(conn, selected_query) if active_tab == "queries" else None
        table_counts = [
            {"name": tbl, "label": lbl, "count": int(conn.execute(f"SELECT COUNT(*) FROM [{tbl}]").fetchone()[0])}
            for tbl, lbl in queries.TABLE_SUMMARY_META
        ]

    return render_page(
        "admin/dashboard.html",
        active_tab=active_tab,
        metrics=metrics,
        tutors=tutors,
        users_list=users_list,
        subjects=subjects,
        requests_list=requests_list,
        lessons_list=lessons_list,
        reviews_list=reviews_list,
        query_catalog=queries.QUERY_CATALOG,
        selected_query=selected_query,
        query_result=query_result,
        table_counts=table_counts,
    )

@bp.route("/queries/export", methods=["GET"])
def admin_export_query():
    require_user(roles=("admin",))
    qname = request.args.get("query", queries.DEFAULT_QUERY_NAME).strip()
    if qname not in queries.QUERY_BY_NAME:
        abort(404)
    with db_session() as conn:
        res = queries.run_named_query(conn, qname, limit=1000)
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(res["columns"])
    writer.writerows(res["rows"])
    safe = re.sub(r"[^0-9A-Za-zА-Яа-яЁё_-]+", "_", qname).strip("_") or "query"
    return send_file(
        io.BytesIO(buf.getvalue().encode("utf-8-sig")),
        mimetype="text/csv", as_attachment=True, download_name=f"{safe}.csv",
    )

@bp.route("/tutors/<int:tutor_id>/verify", methods=["POST"])
def toggle_verify_tutor(tutor_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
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
            add_flash("Статус верификации репетитора обновлён.", "success")
    return redirect("/admin?tab=overview", code=303)

@bp.route("/users/create", methods=["POST"])
def admin_create_user():
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    city = request.form.get("city", "Москва").strip() or "Москва"
    phone = request.form.get("phone", "").strip()
    role = request.form.get("role", "student").strip()
    password = request.form.get("password", "")
    if len(full_name) < 2 or "@" not in email or role not in ("student", "tutor", "admin") or len(password) < 8:
        add_flash("Проверьте имя, email, роль и пароль (от 8 символов).", "error")
        return redirect("/admin?tab=users", code=303)
    with db_session() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users(email, password_hash, full_name, phone, city, role) VALUES (?, ?, ?, ?, ?, ?)",
                (email, hash_password(password), full_name, phone, city, role),
            )
            if role == "tutor":
                conn.execute(
                    "INSERT INTO tutor_profiles(user_id, headline, education, hourly_rate) VALUES (?, ?, ?, ?)",
                    (cur.lastrowid, "Частный преподаватель", "Высшее образование", 1500),
                )
            add_flash("Пользователь создан.", "success")
        except Exception:
            add_flash("Пользователь с таким email уже существует.", "error")
    return redirect("/admin?tab=users", code=303)

@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
def admin_toggle_user(user_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    admin_user = require_user(roles=("admin",))
    if user_id == admin_user["id"]:
        add_flash("Нельзя заблокировать собственный аккаунт.", "error")
        return redirect("/admin?tab=users", code=303)
    with db_session() as conn:
        row = conn.execute("SELECT is_active FROM users WHERE id = ?", (user_id,)).fetchone()
        if row:
            conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (0 if row["is_active"] else 1, user_id))
            add_flash("Статус пользователя обновлён.", "success")
    return redirect("/admin?tab=users", code=303)

@bp.route("/subjects/add", methods=["POST"])
def admin_add_subject():
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    name = request.form.get("name", "").strip()
    direction = request.form.get("direction", "Школьная программа")
    description = request.form.get("description", "").strip()
    if len(name) < 2:
        add_flash("Укажите название предмета.", "error")
        return redirect("/admin?tab=subjects", code=303)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower().encode("ascii", "ignore").decode()).strip("-") or f"subj-{abs(hash(name)) % 10000}"
    with db_session() as conn:
        try:
            conn.execute(
                "INSERT INTO subjects(name, slug, direction, description) VALUES (?, ?, ?, ?)",
                (name, slug, direction, description),
            )
            add_flash(f"Предмет «{name}» добавлен в справочник.", "success")
        except Exception:
            add_flash("Такой предмет уже существует.", "error")
    return redirect("/admin?tab=subjects", code=303)

@bp.route("/subjects/<int:subject_id>/delete", methods=["POST"])
def admin_delete_subject(subject_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    with db_session() as conn:
        try:
            conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
            add_flash("Предмет удалён.", "success")
        except Exception:
            add_flash("Нельзя удалить предмет, к которому привязаны репетиторы, заявки или уроки.", "error")
    return redirect("/admin?tab=subjects", code=303)

@bp.route("/requests/<int:req_id>/status", methods=["POST"])
def admin_request_status(req_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    st = request.form.get("status", "").strip()
    if st in ("open", "matched", "closed"):
        with db_session() as conn:
            conn.execute("UPDATE learning_requests SET status = ? WHERE id = ?", (st, req_id))
            add_flash("Статус заявки обновлён.", "success")
    return redirect("/admin?tab=requests", code=303)

@bp.route("/lessons/<int:lesson_id>/status", methods=["POST"])
def admin_lesson_status(lesson_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    st = request.form.get("status", "").strip()
    if st in ("scheduled", "confirmed", "completed", "cancelled"):
        with db_session() as conn:
            conn.execute("UPDATE lessons SET status = ? WHERE id = ?", (st, lesson_id))
            add_flash("Статус занятия обновлён.", "success")
    return redirect("/admin?tab=lessons", code=303)

@bp.route("/reviews/<int:review_id>/delete", methods=["POST"])
def admin_delete_review(review_id: int):
    validate_csrf(request.form.get("csrf_token", ""))
    require_user(roles=("admin",))
    with db_session() as conn:
        conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
        add_flash("Отзыв удалён.", "success")
    return redirect("/admin?tab=lessons", code=303)
