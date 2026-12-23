from __future__ import annotations

import sqlite3
from typing import Any

QUERY_CATALOG: list[dict[str, str]] = [
    {
        "name": "Рейтинг репетиторов",
        "group": "Каталог",
        "description": "Средняя оценка, ясность объяснения, число отзывов и ставка каждого репетитора.",
        "sql": (
            "SELECT u.full_name AS Репетитор, u.city AS Город, tp.hourly_rate AS Ставка_руб, "
            "tp.experience_years AS Стаж_лет, CASE WHEN tp.is_verified=1 THEN 'Да' ELSE 'Нет' END AS Проверен, "
            "COUNT(r.id) AS Отзывов, COALESCE(ROUND(AVG(r.rating), 2), 0) AS Рейтинг, "
            "COALESCE(ROUND(AVG(r.clarity_score), 2), 0) AS Ясность "
            "FROM users u JOIN tutor_profiles tp ON tp.user_id = u.id "
            "LEFT JOIN reviews r ON r.tutor_id = u.id "
            "WHERE u.role = 'tutor' GROUP BY u.id ORDER BY Рейтинг DESC, Отзывов DESC"
        ),
    },
    {
        "name": "Каталог предметов и ставок",
        "group": "Каталог",
        "description": "Средняя, минимальная и максимальная стоимость часа по каждому учебному предмету.",
        "sql": (
            "SELECT s.name AS Предмет, s.direction AS Направление, COUNT(DISTINCT ts.tutor_id) AS Репетиторов, "
            "COALESCE(ROUND(AVG(ts.rate_per_hour), 0), 0) AS Средняя_ставка, "
            "COALESCE(MIN(ts.rate_per_hour), 0) AS Мин_ставка, COALESCE(MAX(ts.rate_per_hour), 0) AS Макс_ставка "
            "FROM subjects s LEFT JOIN tutor_subjects ts ON ts.subject_id = s.id "
            "GROUP BY s.id ORDER BY Репетиторов DESC, s.name ASC"
        ),
    },
    {
        "name": "Активные заявки учеников",
        "group": "Заявки",
        "description": "Открытые учебные заявки с предметом, целью, бюджетом и числом откликов.",
        "sql": (
            "SELECT lr.id AS Номер, lr.title AS Заявка, s.name AS Предмет, lr.goal AS Цель, "
            "u.full_name AS Ученик, lr.budget_per_hour AS Бюджет_руб, lr.preferred_format AS Формат, "
            "(SELECT COUNT(*) FROM tutor_offers o WHERE o.request_id = lr.id) AS Откликов "
            "FROM learning_requests lr JOIN subjects s ON s.id = lr.subject_id JOIN users u ON u.id = lr.student_id "
            "WHERE lr.status = 'open' ORDER BY lr.id DESC"
        ),
    },
    {
        "name": "Заявки без откликов",
        "group": "Заявки",
        "description": "Открытые заявки учеников, на которые репетиторы ещё не направили предложений.",
        "sql": (
            "SELECT lr.id AS Номер, lr.title AS Заявка, s.name AS Предмет, u.full_name AS Ученик, "
            "lr.budget_per_hour AS Бюджет_руб, lr.created_at AS Создана "
            "FROM learning_requests lr JOIN subjects s ON s.id = lr.subject_id JOIN users u ON u.id = lr.student_id "
            "WHERE lr.status = 'open' AND NOT EXISTS (SELECT 1 FROM tutor_offers o WHERE o.request_id = lr.id) "
            "ORDER BY lr.id DESC"
        ),
    },
    {
        "name": "Сравнение откликов по заявкам",
        "group": "Заявки",
        "description": "Все предложения репетиторов с указанием предложенной ставки и статуса.",
        "sql": (
            "SELECT lr.title AS Заявка, u.full_name AS Репетитор, o.proposed_rate AS Ставка_руб, "
            "o.status AS Статус, o.created_at AS Дата "
            "FROM tutor_offers o JOIN learning_requests lr ON lr.id = o.request_id JOIN users u ON u.id = o.tutor_id "
            "ORDER BY lr.id ASC, o.proposed_rate ASC"
        ),
    },
    {
        "name": "Расписание предстоящих уроков",
        "group": "Занятия",
        "description": "Запланированные и подтверждённые уроки с датой, временем, предметом и участниками.",
        "sql": (
            "SELECT l.id AS Номер, l.scheduled_date AS Дата, l.scheduled_time AS Время, "
            "s.name AS Предмет, us.full_name AS Ученик, ut.full_name AS Репетитор, "
            "l.format_type AS Формат, l.price AS Цена_руб, l.status AS Статус "
            "FROM lessons l JOIN subjects s ON s.id = l.subject_id "
            "JOIN users us ON us.id = l.student_id JOIN users ut ON ut.id = l.tutor_id "
            "WHERE l.status IN ('scheduled', 'confirmed') ORDER BY l.scheduled_date ASC, l.scheduled_time ASC"
        ),
    },
    {
        "name": "Доход и нагрузка репетиторов",
        "group": "Аналитика",
        "description": "Число всех, проведённых и отменённых уроков, а также выручка по проведённым занятиям.",
        "sql": (
            "SELECT u.full_name AS Репетитор, COUNT(l.id) AS Всего_уроков, "
            "SUM(CASE WHEN l.status='completed' THEN 1 ELSE 0 END) AS Проведено, "
            "SUM(CASE WHEN l.status='cancelled' THEN 1 ELSE 0 END) AS Отменено, "
            "COALESCE(SUM(CASE WHEN l.status='completed' THEN l.price ELSE 0 END), 0) AS Выручка_руб "
            "FROM users u JOIN tutor_profiles tp ON tp.user_id = u.id LEFT JOIN lessons l ON l.tutor_id = u.id "
            "GROUP BY u.id ORDER BY Выручка_руб DESC, Проведено DESC"
        ),
    },
    {
        "name": "Активность учеников",
        "group": "Аналитика",
        "description": "Количество заявок, уроков, отзывов и избранных репетиторов по каждому ученику.",
        "sql": (
            "SELECT u.full_name AS Ученик, u.city AS Город, "
            "(SELECT COUNT(*) FROM learning_requests r WHERE r.student_id = u.id) AS Заявок, "
            "(SELECT COUNT(*) FROM lessons l WHERE l.student_id = u.id) AS Уроков, "
            "(SELECT COUNT(*) FROM reviews rv WHERE rv.student_id = u.id) AS Отзывов, "
            "(SELECT COUNT(*) FROM saved_tutors st WHERE st.student_id = u.id) AS В_избранном "
            "FROM users u WHERE u.role = 'student' ORDER BY Уроков DESC, u.full_name ASC"
        ),
    },
    {
        "name": "Сводка уроков по статусам",
        "group": "Занятия",
        "description": "Общее количество уроков, суммарная и средняя стоимость в разрезе статусов.",
        "sql": (
            "SELECT status AS Статус, COUNT(*) AS Уроков, SUM(price) AS Сумма_руб, "
            "ROUND(AVG(price), 0) AS Средняя_цена, SUM(is_trial) AS Пробных "
            "FROM lessons GROUP BY status ORDER BY Уроков DESC"
        ),
    },
    {
        "name": "Популярность репетиторов в избранном",
        "group": "Аналитика",
        "description": "Сколько раз каждого репетитора сохранили в избранное ученики.",
        "sql": (
            "SELECT u.full_name AS Репетитор, tp.headline AS Специализация, COUNT(st.student_id) AS Сохранений "
            "FROM users u JOIN tutor_profiles tp ON tp.user_id = u.id LEFT JOIN saved_tutors st ON st.tutor_id = u.id "
            "GROUP BY u.id ORDER BY Сохранений DESC, u.full_name ASC"
        ),
    },
    {
        "name": "Свободные окна расписания",
        "group": "Каталог",
        "description": "Доступные временные слоты репетиторов по дням недели и формату.",
        "sql": (
            "SELECT u.full_name AS Репетитор, a.day_of_week AS День_недели, "
            "a.start_time || '–' || a.end_time AS Время, a.format_type AS Формат "
            "FROM availability_slots a JOIN users u ON u.id = a.tutor_id "
            "WHERE a.is_available = 1 ORDER BY a.day_of_week ASC, a.start_time ASC"
        ),
    },
    {
        "name": "Переписка по занятиям",
        "group": "Занятия",
        "description": "Количество сообщений и дата последнего сообщения в каждом уроке.",
        "sql": (
            "SELECT l.id AS Урок, s.name AS Предмет, us.full_name AS Ученик, ut.full_name AS Репетитор, "
            "COUNT(m.id) AS Сообщений, COALESCE(MAX(m.created_at), '—') AS Последнее_сообщение "
            "FROM lessons l JOIN subjects s ON s.id = l.subject_id "
            "JOIN users us ON us.id = l.student_id JOIN users ut ON ut.id = l.tutor_id "
            "LEFT JOIN lesson_messages m ON m.lesson_id = l.id "
            "GROUP BY l.id ORDER BY Сообщений DESC, l.id DESC"
        ),
    },
    {
        "name": "Непрочитанные уведомления",
        "group": "Служебные",
        "description": "Уведомления пользователей, которые ещё не отмечены прочитанными.",
        "sql": (
            "SELECT n.id AS Код, u.full_name AS Получатель, u.role AS Роль, n.title AS Заголовок, "
            "n.body AS Текст, n.created_at AS Дата "
            "FROM notifications n JOIN users u ON u.id = n.user_id "
            "WHERE n.is_read = 0 ORDER BY n.id DESC"
        ),
    },
    {
        "name": "Неверифицированные репетиторы",
        "group": "Модерация",
        "description": "Анкеты преподавателей, ожидающие проверки диплома администратором.",
        "sql": (
            "SELECT u.id AS Код, u.full_name AS Репетитор, u.email AS Email, u.city AS Город, "
            "tp.education AS Образование, tp.experience_years AS Стаж_лет, tp.hourly_rate AS Ставка_руб "
            "FROM users u JOIN tutor_profiles tp ON tp.user_id = u.id "
            "WHERE tp.is_verified = 0 ORDER BY u.id ASC"
        ),
    },
    {
        "name": "Конверсия заявок по направлениям",
        "group": "Аналитика",
        "description": "Соотношение открытых, подобранных и закрытых заявок по учебным направлениям.",
        "sql": (
            "SELECT s.direction AS Направление, COUNT(lr.id) AS Всего_заявок, "
            "SUM(CASE WHEN lr.status='open' THEN 1 ELSE 0 END) AS Открытых, "
            "SUM(CASE WHEN lr.status='matched' THEN 1 ELSE 0 END) AS Подобран_репетитор, "
            "SUM(CASE WHEN lr.status='closed' THEN 1 ELSE 0 END) AS Закрытых "
            "FROM subjects s LEFT JOIN learning_requests lr ON lr.subject_id = s.id "
            "GROUP BY s.direction ORDER BY Всего_заявок DESC"
        ),
    },
    {
        "name": "Сводка отзывов по предметам",
        "group": "Аналитика",
        "description": "Средняя оценка качества преподавания и ясности материала по каждому предмету.",
        "sql": (
            "SELECT s.name AS Предмет, COUNT(r.id) AS Отзывов, "
            "COALESCE(ROUND(AVG(r.rating), 2), 0) AS Средний_балл, "
            "COALESCE(ROUND(AVG(r.clarity_score), 2), 0) AS Ясность_объяснения "
            "FROM subjects s LEFT JOIN lessons l ON l.subject_id = s.id LEFT JOIN reviews r ON r.lesson_id = l.id "
            "GROUP BY s.id HAVING COUNT(r.id) > 0 ORDER BY Средний_балл DESC, Отзывов DESC"
        ),
    },
]

QUERY_BY_NAME: dict[str, dict[str, str]] = {q["name"]: q for q in QUERY_CATALOG}
DEFAULT_QUERY_NAME = QUERY_CATALOG[0]["name"]

TABLE_SUMMARY_META: tuple[tuple[str, str], ...] = (
    ("users", "Пользователи"),
    ("subjects", "Учебные предметы"),
    ("tutor_profiles", "Анкеты репетиторов"),
    ("tutor_subjects", "Предметы и ставки репетиторов"),
    ("availability_slots", "Окна расписания"),
    ("learning_requests", "Учебные заявки"),
    ("tutor_offers", "Отклики репетиторов"),
    ("lessons", "Занятия"),
    ("lesson_messages", "Чат занятий"),
    ("reviews", "Отзывы"),
    ("saved_tutors", "Избранные репетиторы"),
    ("notifications", "Уведомления"),
)

def install_views(conn: sqlite3.Connection) -> int:
    for item in QUERY_CATALOG:
        name = item["name"].replace('"', '""')
        conn.execute(f'DROP VIEW IF EXISTS "{name}"')
        conn.execute(f'CREATE VIEW "{name}" AS {item["sql"]}')
    return len(QUERY_CATALOG)

def run_named_query(conn: sqlite3.Connection, name: str, limit: int = 100) -> dict[str, Any]:
    if name not in QUERY_BY_NAME:
        raise KeyError(name)
    safe_name = name.replace('"', '""')
    cur = conn.execute(f'SELECT * FROM "{safe_name}" LIMIT ?', (limit + 1,))
    columns = [d[0] for d in (cur.description or [])]
    fetched = cur.fetchall()
    truncated = len(fetched) > limit
    rows = [[("" if row[i] is None else str(row[i])) for i in range(len(columns))] for row in fetched[:limit]]
    return {
        "meta": QUERY_BY_NAME[name],
        "columns": columns,
        "rows": rows,
        "truncated": truncated,
    }
