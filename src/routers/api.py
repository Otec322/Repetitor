"""REST API v1 для внешних клиентов и мобильных приложений (OpenAPI / Swagger)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..database import db_session

router = APIRouter()


@router.get("/subjects", summary="Список доступных предметов")
def api_subjects():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.name, s.slug, s.direction, s.description,
                   COUNT(DISTINCT ts.tutor_id) AS tutors_count
            FROM subjects s
            LEFT JOIN tutor_subjects ts ON ts.subject_id = s.id
            WHERE s.is_active = 1
            GROUP BY s.id
            ORDER BY s.direction, s.name
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/tutors", summary="Поиск репетиторов с фильтрацией")
def api_tutors(
    subject_id: int | None = Query(default=None),
    teaching_format: str | None = Query(default=None),
    max_rate: int | None = Query(default=None),
    verified_only: bool = Query(default=False),
    q: str | None = Query(default=None),
):
    sql = """
        SELECT u.id, u.full_name, u.city, tp.headline, tp.education,
               tp.experience_years, tp.teaching_format, tp.hourly_rate,
               tp.trial_price, tp.is_verified,
               COALESCE(ROUND(AVG(r.rating), 2), 0) AS avg_rating,
               COUNT(DISTINCT r.id) AS reviews_count
        FROM users u
        JOIN tutor_profiles tp ON tp.user_id = u.id
        LEFT JOIN reviews r ON r.tutor_id = u.id
        WHERE u.role = 'tutor' AND u.is_active = 1
    """
    params: list = []
    if subject_id:
        sql += " AND EXISTS (SELECT 1 FROM tutor_subjects ts WHERE ts.tutor_id = u.id AND ts.subject_id = ?)"
        params.append(subject_id)
    if teaching_format in ("online", "offline"):
        sql += " AND (tp.teaching_format = ? OR tp.teaching_format = 'both')"
        params.append(teaching_format)
    if max_rate:
        sql += " AND tp.hourly_rate <= ?"
        params.append(max_rate)
    if verified_only:
        sql += " AND tp.is_verified = 1"
    if q:
        like = f"%{q.strip()}%"
        sql += " AND (u.full_name LIKE ? OR tp.headline LIKE ? OR tp.education LIKE ?)"
        params.extend([like, like, like])
    sql += " GROUP BY u.id ORDER BY tp.is_verified DESC, avg_rating DESC, tp.experience_years DESC"

    with db_session() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"count": len(rows), "items": [dict(r) for r in rows]}


@router.get("/tutors/{tutor_id}", summary="Подробная карточка репетитора")
def api_tutor_detail(tutor_id: int):
    with db_session() as conn:
        tutor = conn.execute(
            """
            SELECT u.id, u.full_name, u.city, tp.headline, tp.education, tp.degree_info,
                   tp.bio, tp.experience_years, tp.teaching_format, tp.hourly_rate,
                   tp.trial_price, tp.is_verified,
                   COALESCE(ROUND(AVG(r.rating), 2), 0) AS avg_rating,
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
            raise HTTPException(status_code=404, detail="Репетитор не найден.")
        subjects = conn.execute(
            """
            SELECT s.id, s.name, ts.level_label, ts.rate_per_hour
            FROM tutor_subjects ts
            JOIN subjects s ON s.id = ts.subject_id
            WHERE ts.tutor_id = ?
            ORDER BY s.name
            """,
            (tutor_id,),
        ).fetchall()
        slots = conn.execute(
            """
            SELECT id, day_of_week, start_time, end_time, format_type
            FROM availability_slots
            WHERE tutor_id = ? AND is_available = 1
            ORDER BY day_of_week, start_time
            """,
            (tutor_id,),
        ).fetchall()
    return {
        "tutor": dict(tutor),
        "subjects": [dict(s) for s in subjects],
        "availability_slots": [dict(sl) for sl in slots],
    }


@router.get("/stats", summary="Сводная статистика платформы")
def api_stats():
    with db_session() as conn:
        tutors = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'tutor' AND is_active = 1").fetchone()[0]
        students = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'student' AND is_active = 1").fetchone()[0]
        lessons_done = conn.execute("SELECT COUNT(*) FROM lessons WHERE status = 'completed'").fetchone()[0]
        open_requests = conn.execute("SELECT COUNT(*) FROM learning_requests WHERE status = 'open'").fetchone()[0]
        avg_rating = conn.execute("SELECT COALESCE(ROUND(AVG(rating), 2), 0) FROM reviews").fetchone()[0]
    return {
        "tutors": tutors,
        "students": students,
        "completed_lessons": lessons_done,
        "open_requests": open_requests,
        "average_rating": avg_rating,
    }
