"""Наполнение базы данных «НаставникПро» демонстрационными данными."""
from __future__ import annotations

from src.database import db_session, init_db
from src.security import hash_password


def seed() -> None:
    init_db()
    with db_session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            print("База данных уже содержит записи — повторное наполнение пропущено.")
            return

        # 1. Справочник предметов
        subjects_data = [
            ("Математика", "math", "ОГЭ и ЕГЭ", "Алгебра, геометрия, профильный и базовый ЕГЭ"),
            ("Физика", "physics", "ОГЭ и ЕГЭ", "Механика, электричество, оптика, олимпиадные задачи"),
            ("Английский язык", "english", "Иностранные языки", "Разговорный английский, IELTS, ЕГЭ, грамматика"),
            ("Информатика и Python", "informatics", "IT и олимпиады", "ЕГЭ по информатике, алгоритмы, Python и SQL"),
            ("Русский язык", "russian", "ОГЭ и ЕГЭ", "Сочинение, орфография, пунктуация, подготовка к экзаменам"),
            ("Химия", "chemistry", "ОГЭ и ЕГЭ", "Органическая и неорганическая химия для медвузов"),
            ("Биология", "biology", "Школьная программа", "Ботаника, анатомия, генетика, подготовка к ОГЭ/ЕГЭ"),
            ("История", "history", "Школьная программа", "История России и всемирная история, работа с картами"),
            ("Обществознание", "social", "ОГЭ и ЕГЭ", "Право, экономика, социология и разбор эссе"),
            ("Немецкий язык", "german", "Иностранные языки", "Уровни A1–C1, TestDaF и разговорная практика"),
        ]
        conn.executemany(
            "INSERT INTO subjects(name, slug, direction, description) VALUES (?, ?, ?, ?)",
            subjects_data,
        )
        subj = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM subjects").fetchall()}

        # 2. Пользователи (пароль для всех демо-аккаунтов: TutorPass2026!)
        pwd = hash_password("TutorPass2026!")
        users = [
            ("admin@nastavnik.local", pwd, "Елена Смирнова", "+7 (900) 100-00-01", "Москва", "admin"),
            ("student@nastavnik.local", pwd, "Артём Кузнецов", "+7 (916) 220-11-45", "Москва", "student"),
            ("anna.student@nastavnik.local", pwd, "Анна Морозова", "+7 (921) 340-55-12", "Санкт-Петербург", "student"),
            ("math.tutor@nastavnik.local", pwd, "Дмитрий Орлов", "+7 (903) 510-22-80", "Москва", "tutor"),
            ("eng.tutor@nastavnik.local", pwd, "Ольга Лебедева", "+7 (911) 604-31-90", "Санкт-Петербург", "tutor"),
            ("it.tutor@nastavnik.local", pwd, "Максим Громов", "+7 (985) 777-40-18", "Казань", "tutor"),
            ("phys.tutor@nastavnik.local", pwd, "Сергей Белов", "+7 (926) 802-19-33", "Новосибирск", "tutor"),
            ("chem.tutor@nastavnik.local", pwd, "Наталья Крылова", "+7 (905) 311-62-40", "Екатеринбург", "tutor"),
            ("rus.tutor@nastavnik.local", pwd, "Татьяна Зайцева", "+7 (910) 445-78-02", "Москва", "tutor"),
        ]
        conn.executemany(
            "INSERT INTO users(email, password_hash, full_name, phone, city, role) VALUES (?, ?, ?, ?, ?, ?)",
            users,
        )
        u = {r["email"]: r["id"] for r in conn.execute("SELECT id, email FROM users").fetchall()}

        # 3. Анкеты репетиторов
        profiles = [
            (
                u["math.tutor@nastavnik.local"],
                "Эксперт по профильному ЕГЭ по математике и олимпиадам",
                "МГУ им. М. В. Ломоносова, мехмат",
                "Кандидат физико-математических наук",
                "Готовлю к профильному ЕГЭ на 85+ баллов и поступлению в технические вузы. На первом уроке проводим полную диагностику и составляем пошаговый план до экзамена.",
                11, "both", 2400, 0, 1,
            ),
            (
                u["eng.tutor@nastavnik.local"],
                "Преподаватель английского (IELTS, ЕГЭ, разговорная практика)",
                "СПбГУ, филологический факультет",
                "Сертификат CELTA, уровень C2",
                "Работаю по коммуникативной методике без зубрёжки. Помогаю преодолеть языковой барьер и уверенно сдавать устную часть экзаменов.",
                8, "online", 1900, 0, 1,
            ),
            (
                u["it.tutor@nastavnik.local"],
                "Репетитор по информатике ЕГЭ, Python и алгоритмам",
                "Университет Иннополис",
                "Магистр программной инженерии",
                "Разбираем все задания ЕГЭ по информатике с практикой на Python, учимся писать чистый код и решать задачи повышенной сложности.",
                6, "online", 2100, 500, 1,
            ),
            (
                u["phys.tutor@nastavnik.local"],
                "Физика для 7–11 классов, ОГЭ и профильного ЕГЭ",
                "НГУ, физический факультет",
                "Магистр физики",
                "Объясняю сложные законы через наглядные модели и реальные эксперименты. Учимся выводить формулы, а не заучивать их наизусть.",
                9, "both", 1800, 0, 1,
            ),
            (
                u["chem.tutor@nastavnik.local"],
                "Химия и биология для поступления в медицинские вузы",
                "УрФУ, институт естественных наук",
                "Специалист по аналитической химии",
                "Системная подготовка к ЕГЭ по химии и биологии, разбор цепочек превращений и расчётных задач.",
                7, "online", 1700, 0, 1,
            ),
            (
                u["rus.tutor@nastavnik.local"],
                "Русский язык и обществознание: ОГЭ, ЕГЭ и итоговое сочинение",
                "МПГУ, институт филологии",
                "Учитель высшей категории",
                "Отрабатываем структуру сочинения, сложные правила пунктуации и типичные ловушки КИМ.",
                5, "both", 1500, 0, 0,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO tutor_profiles(
                user_id, headline, education, degree_info, bio,
                experience_years, teaching_format, hourly_rate, trial_price, is_verified
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            profiles,
        )

        # 4. Предметы репетиторов
        ts_data = [
            (u["math.tutor@nastavnik.local"], subj["math"], "10–11 класс / ЕГЭ", 2400),
            (u["math.tutor@nastavnik.local"], subj["math"], "5–9 класс / ОГЭ", 1900),
            (u["eng.tutor@nastavnik.local"], subj["english"], "10–11 класс / ЕГЭ", 1900),
            (u["eng.tutor@nastavnik.local"], subj["english"], "ВУЗ и взрослые", 2100),
            (u["eng.tutor@nastavnik.local"], subj["german"], "5–9 класс / ОГЭ", 1700),
            (u["it.tutor@nastavnik.local"], subj["informatics"], "10–11 класс / ЕГЭ", 2100),
            (u["it.tutor@nastavnik.local"], subj["informatics"], "ВУЗ и взрослые", 2300),
            (u["phys.tutor@nastavnik.local"], subj["physics"], "10–11 класс / ЕГЭ", 1800),
            (u["phys.tutor@nastavnik.local"], subj["math"], "5–9 класс / ОГЭ", 1600),
            (u["chem.tutor@nastavnik.local"], subj["chemistry"], "10–11 класс / ЕГЭ", 1700),
            (u["chem.tutor@nastavnik.local"], subj["biology"], "10–11 класс / ЕГЭ", 1650),
            (u["rus.tutor@nastavnik.local"], subj["russian"], "10–11 класс / ЕГЭ", 1500),
            (u["rus.tutor@nastavnik.local"], subj["social"], "5–9 класс / ОГЭ", 1400),
        ]
        conn.executemany(
            "INSERT INTO tutor_subjects(tutor_id, subject_id, level_label, rate_per_hour) VALUES (?, ?, ?, ?)",
            ts_data,
        )

        # 5. Расписание свободных слотов
        slots_data = [
            (u["math.tutor@nastavnik.local"], 1, "17:00", "20:00", "online"),
            (u["math.tutor@nastavnik.local"], 3, "18:00", "21:00", "online"),
            (u["math.tutor@nastavnik.local"], 6, "11:00", "15:00", "offline"),
            (u["eng.tutor@nastavnik.local"], 2, "16:00", "20:00", "online"),
            (u["eng.tutor@nastavnik.local"], 4, "16:00", "20:00", "online"),
            (u["it.tutor@nastavnik.local"], 2, "18:00", "21:00", "online"),
            (u["it.tutor@nastavnik.local"], 5, "17:00", "20:00", "online"),
            (u["phys.tutor@nastavnik.local"], 1, "15:00", "18:00", "online"),
            (u["chem.tutor@nastavnik.local"], 3, "17:00", "20:00", "online"),
            (u["rus.tutor@nastavnik.local"], 4, "17:30", "20:30", "online"),
        ]
        conn.executemany(
            "INSERT INTO availability_slots(tutor_id, day_of_week, start_time, end_time, format_type) VALUES (?, ?, ?, ?, ?)",
            slots_data,
        )

        # 6. Учебные заявки и предложения
        cur = conn.execute(
            """
            INSERT INTO learning_requests(student_id, subject_id, title, goal, preferred_format, budget_per_hour, schedule_note, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                u["student@nastavnik.local"],
                subj["informatics"],
                "Подготовка к ЕГЭ по информатике с нуля на Python",
                "Подготовка к ЕГЭ",
                "online",
                2200,
                "Вт и Пт после 18:00 МСК",
                "Учусь в 11 классе, базовые знания алгоритмов есть, хочу системно разобрать задания 24–27 и выйти на 85+ баллов.",
            ),
        )
        req1 = cur.lastrowid
        conn.execute(
            """
            INSERT INTO learning_requests(student_id, subject_id, title, goal, preferred_format, budget_per_hour, schedule_note, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                u["anna.student@nastavnik.local"],
                subj["english"],
                "Разговорный английский B1 -> B2 для учёбы и стажировки",
                "Разговорная практика",
                "online",
                2000,
                "Будни утром или вечером",
                "Нужно подтянуть беглость речи, аудирование и деловую переписку за 4 месяца. Интересуют интерактивные занятия.",
            ),
        )
        conn.execute(
            "INSERT INTO tutor_offers(request_id, tutor_id, proposed_rate, study_plan) VALUES (?, ?, ?, ?)",
            (
                req1,
                u["it.tutor@nastavnik.local"],
                2100,
                "Проведём диагностику на первом занятии, закроем пробелы по Python за 3 недели и перейдём к разбору задач второй части с еженедельными пробниками.",
            ),
        )

        # 7. Занятия, переписка и отзывы
        cur_l1 = conn.execute(
            """
            INSERT INTO lessons(
                student_id, tutor_id, subject_id, scheduled_date, scheduled_time,
                duration_min, format_type, meeting_place, price, is_trial, status,
                homework_note, tutor_summary
            ) VALUES (?, ?, ?, '2026-12-10', '18:00', 60, 'online', 'Онлайн-комната НаставникПро', 2400, 0, 'completed',
                      'Решить варианты 1–3 по параметрам из сборника.',
                      'Разобрали графический метод решения задач с параметрами, ученик уверенно строит области.')
            """,
            (u["student@nastavnik.local"], u["math.tutor@nastavnik.local"], subj["math"]),
        )
        l1 = cur_l1.lastrowid

        cur_l2 = conn.execute(
            """
            INSERT INTO lessons(
                student_id, tutor_id, subject_id, scheduled_date, scheduled_time,
                duration_min, format_type, meeting_place, price, is_trial, status,
                homework_note, tutor_summary
            ) VALUES (?, ?, ?, '2026-12-11', '19:00', 60, 'online', 'Онлайн-комната НаставникПро', 1900, 0, 'completed',
                      'Подготовить мини-эссе на тему технологий (180 слов).',
                      'Проработали структуру аргументации и устную часть, словарный запас расширен на 25 выражений.')
            """,
            (u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"], subj["english"]),
        )
        l2 = cur_l2.lastrowid

        cur_l3 = conn.execute(
            """
            INSERT INTO lessons(
                student_id, tutor_id, subject_id, scheduled_date, scheduled_time,
                duration_min, format_type, meeting_place, price, is_trial, status
            ) VALUES (?, ?, ?, '2026-12-18', '18:30', 60, 'online', 'Онлайн-комната НаставникПро', 0, 1, 'confirmed')
            """,
            (u["student@nastavnik.local"], u["phys.tutor@nastavnik.local"], subj["physics"]),
        )
        l3 = cur_l3.lastrowid

        conn.executemany(
            "INSERT INTO lesson_messages(lesson_id, sender_id, body) VALUES (?, ?, ?)",
            [
                (l3, u["student@nastavnik.local"], "Здравствуйте! Хочу разобрать задачи по электростатике и законам Кирхгофа."),
                (l3, u["phys.tutor@nastavnik.local"], "Добрый день, Артём! Подготовил подборку задач и интерактивную схему, жду вас в 18:30."),
            ],
        )

        conn.executemany(
            "INSERT INTO reviews(lesson_id, student_id, tutor_id, rating, clarity_score, comment) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (l1, u["student@nastavnik.local"], u["math.tutor@nastavnik.local"], 5, 5, "Очень структурированные занятия! Наконец-то понял задачи с параметрами."),
                (l2, u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"], 5, 5, "Замечательный преподаватель, весь урок говорим на английском в комфортном темпе."),
            ],
        )

        conn.execute(
            "INSERT INTO saved_tutors(student_id, tutor_id) VALUES (?, ?)",
            (u["student@nastavnik.local"], u["math.tutor@nastavnik.local"]),
        )
        conn.execute(
            "INSERT INTO notifications(user_id, title, body, link_url) VALUES (?, ?, ?, ?)",
            (
                u["student@nastavnik.local"],
                "Новое предложение от репетитора",
                "Максим Громов откликнулся на вашу заявку по информатике (2100 ₽/ч).",
                f"/requests/{req1}",
            ),
        )
    print("Демонстрационные данные «НаставникПро» успешно загружены.")


if __name__ == "__main__":
    seed()
