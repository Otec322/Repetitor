from __future__ import annotations

from src.database import db_session, init_db
from src.security import hash_password

def seed() -> None:
    init_db()
    with db_session() as conn:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 15:
            return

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
            ("Французский язык", "french", "Иностранные языки", "DELF/DALF, постановка произношения и разговорная речь"),
            ("Литература", "literature", "ОГЭ и ЕГЭ", "Анализ произведений, сочинения и подготовка к ЕГЭ"),
            ("География", "geography", "Школьная программа", "Физическая и экономическая география, карты и задачи ОГЭ"),
            ("Алгоритмы и C++", "cpp-algo", "IT и олимпиады", "Олимпиадное программирование, графы и динамическое программирование"),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO subjects(name, slug, direction, description) VALUES (?, ?, ?, ?)",
            subjects_data,
        )
        subj = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM subjects").fetchall()}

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
            ("hist.tutor@nastavnik.local", pwd, "Андрей Власов", "+7 (912) 300-41-55", "Ижевск", "tutor"),
            ("ger.tutor@nastavnik.local", pwd, "Ирина Фомина", "+7 (921) 881-09-24", "Санкт-Петербург", "tutor"),
            ("algo.tutor@nastavnik.local", pwd, "Никита Егоров", "+7 (917) 515-60-88", "Казань", "tutor"),
            ("denis.student@nastavnik.local", pwd, "Денис Соколов", "+7 (912) 701-22-14", "Ижевск", "student"),
            ("polina.student@nastavnik.local", pwd, "Полина Волкова", "+7 (903) 618-45-30", "Москва", "student"),
            ("ivan.student@nastavnik.local", pwd, "Иван Павлов", "+7 (917) 402-77-91", "Казань", "student"),
            ("sofia.student@nastavnik.local", pwd, "София Никитина", "+7 (905) 219-83-60", "Екатеринбург", "student"),
            ("kirill.student@nastavnik.local", pwd, "Кирилл Захаров", "+7 (926) 904-12-35", "Новосибирск", "student"),
            ("orlov@nastavnik.local", pwd, "Дмитрий Орлов (резерв)", "+7 (903) 510-22-81", "Москва", "tutor"),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO users(email, password_hash, full_name, phone, city, role) VALUES (?, ?, ?, ?, ?, ?)",
            users,
        )
        u = {r["email"]: r["id"] for r in conn.execute("SELECT id, email FROM users").fetchall()}

        profiles = [
            (u["math.tutor@nastavnik.local"], "Эксперт по профильному ЕГЭ по математике и олимпиадам", "МГУ им. М. В. Ломоносова, мехмат", "Кандидат физико-математических наук", "Готовлю к профильному ЕГЭ на 85+ баллов и поступлению в технические вузы.", 11, "both", 2400, 0, 1),
            (u["eng.tutor@nastavnik.local"], "Преподаватель английского (IELTS, ЕГЭ, разговорная практика)", "СПбГУ, филологический факультет", "Сертификат CELTA, уровень C2", "Работаю по коммуникативной методике без зубрёжки.", 8, "online", 1900, 0, 1),
            (u["it.tutor@nastavnik.local"], "Репетитор по информатике ЕГЭ, Python и алгоритмам", "Университет Иннополис", "Магистр программной инженерии", "Разбираем все задания ЕГЭ по информатике с практикой на Python и SQL.", 6, "online", 2100, 500, 1),
            (u["phys.tutor@nastavnik.local"], "Физика для 7–11 классов, ОГЭ и профильного ЕГЭ", "НГУ, физический факультет", "Магистр физики", "Объясняю сложные законы через наглядные модели и реальные задачи.", 9, "both", 1800, 0, 1),
            (u["chem.tutor@nastavnik.local"], "Химия и биология для поступления в медицинские вузы", "УрФУ, институт естественных наук", "Специалист по аналитической химии", "Системная подготовка к ЕГЭ по химии и биологии, разбор цепочек и задач.", 7, "online", 1700, 0, 1),
            (u["rus.tutor@nastavnik.local"], "Русский язык и обществознание: ОГЭ, ЕГЭ и итоговое сочинение", "МПГУ, институт филологии", "Учитель высшей категории", "Отрабатываем структуру сочинения, пунктуацию и типичные ловушки КИМ.", 5, "both", 1500, 0, 0),
            (u["hist.tutor@nastavnik.local"], "История, обществознание и география для ОГЭ и ЕГЭ", "УдГУ, институт истории и социологии", "Магистр истории", "Системная работа с датами, историческими картами и аргументацией.", 6, "both", 1400, 0, 1),
            (u["ger.tutor@nastavnik.local"], "Немецкий и французский языки для экзаменов и учёбы", "РГПУ им. А. И. Герцена", "Диплом преподавателя иностранных языков", "Подготовка к международным сертификатам TestDaF, DELF и школьным олимпиадам.", 7, "online", 2000, 0, 1),
            (u["algo.tutor@nastavnik.local"], "Олимпиадное программирование на C++ и Python", "КФУ, ИТИС", "Призёр студенческих олимпиад ICPC", "Готовлю к ВсОШ, перечневым олимпиадам и сложным задачам ЕГЭ.", 4, "online", 2200, 0, 0),
            (u["orlov@nastavnik.local"], "Профильная математика и геометрия", "МГУ им. М. В. Ломоносова", "Преподаватель математики", "Индивидуальная подготовка к профильному ЕГЭ.", 9, "online", 2300, 0, 1),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO tutor_profiles(
                user_id, headline, education, degree_info, bio,
                experience_years, teaching_format, hourly_rate, trial_price, is_verified
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            profiles,
        )

        ts_rows = [
            (u["math.tutor@nastavnik.local"], subj["math"], "10–11 класс / ЕГЭ", 2400),
            (u["math.tutor@nastavnik.local"], subj["math"], "5–9 класс / ОГЭ", 2000),
            (u["eng.tutor@nastavnik.local"], subj["english"], "10–11 класс / ЕГЭ", 1900),
            (u["eng.tutor@nastavnik.local"], subj["english"], "ВУЗ и взрослые", 2100),
            (u["it.tutor@nastavnik.local"], subj["informatics"], "10–11 класс / ЕГЭ", 2100),
            (u["it.tutor@nastavnik.local"], subj["informatics"], "5–9 класс / ОГЭ", 1700),
            (u["it.tutor@nastavnik.local"], subj["math"], "5–9 класс / ОГЭ", 1600),
            (u["phys.tutor@nastavnik.local"], subj["physics"], "10–11 класс / ЕГЭ", 1800),
            (u["phys.tutor@nastavnik.local"], subj["physics"], "5–9 класс / ОГЭ", 1500),
            (u["phys.tutor@nastavnik.local"], subj["math"], "10–11 класс / ЕГЭ", 1700),
            (u["chem.tutor@nastavnik.local"], subj["chemistry"], "10–11 класс / ЕГЭ", 1700),
            (u["chem.tutor@nastavnik.local"], subj["biology"], "10–11 класс / ЕГЭ", 1600),
            (u["rus.tutor@nastavnik.local"], subj["russian"], "10–11 класс / ЕГЭ", 1500),
            (u["rus.tutor@nastavnik.local"], subj["social"], "10–11 класс / ЕГЭ", 1500),
            (u["rus.tutor@nastavnik.local"], subj["literature"], "10–11 класс / ЕГЭ", 1600),
            (u["hist.tutor@nastavnik.local"], subj["history"], "10–11 класс / ЕГЭ", 1400),
            (u["hist.tutor@nastavnik.local"], subj["social"], "5–9 класс / ОГЭ", 1300),
            (u["hist.tutor@nastavnik.local"], subj["geography"], "5–9 класс / ОГЭ", 1200),
            (u["ger.tutor@nastavnik.local"], subj["german"], "ВУЗ и взрослые", 2000),
            (u["ger.tutor@nastavnik.local"], subj["french"], "5–9 класс / ОГЭ", 1800),
            (u["algo.tutor@nastavnik.local"], subj["cpp-algo"], "10–11 класс / ЕГЭ", 2200),
            (u["algo.tutor@nastavnik.local"], subj["informatics"], "10–11 класс / ЕГЭ", 2000),
            (u["orlov@nastavnik.local"], subj["math"], "10–11 класс / ЕГЭ", 2300),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO tutor_subjects(tutor_id, subject_id, level_label, rate_per_hour) VALUES (?, ?, ?, ?)",
            ts_rows,
        )

        slots_rows = [
            (u["math.tutor@nastavnik.local"], 1, "17:00", "18:30", "online"),
            (u["math.tutor@nastavnik.local"], 3, "18:00", "19:30", "both" if False else "online"),
            (u["math.tutor@nastavnik.local"], 6, "11:00", "13:00", "offline"),
            (u["eng.tutor@nastavnik.local"], 2, "19:00", "20:00", "online"),
            (u["eng.tutor@nastavnik.local"], 4, "19:00", "20:00", "online"),
            (u["eng.tutor@nastavnik.local"], 6, "12:00", "13:00", "online"),
            (u["it.tutor@nastavnik.local"], 1, "19:00", "20:30", "online"),
            (u["it.tutor@nastavnik.local"], 5, "18:00", "19:30", "online"),
            (u["phys.tutor@nastavnik.local"], 2, "17:00", "18:00", "online"),
            (u["phys.tutor@nastavnik.local"], 4, "17:00", "18:00", "offline"),
            (u["chem.tutor@nastavnik.local"], 3, "16:30", "18:00", "online"),
            (u["chem.tutor@nastavnik.local"], 5, "16:30", "18:00", "online"),
            (u["rus.tutor@nastavnik.local"], 1, "16:00", "17:00", "online"),
            (u["rus.tutor@nastavnik.local"], 4, "18:00", "19:00", "offline"),
            (u["hist.tutor@nastavnik.local"], 2, "16:00", "17:30", "online"),
            (u["hist.tutor@nastavnik.local"], 6, "14:00", "15:30", "offline"),
            (u["ger.tutor@nastavnik.local"], 3, "19:00", "20:00", "online"),
            (u["ger.tutor@nastavnik.local"], 5, "19:00", "20:00", "online"),
            (u["algo.tutor@nastavnik.local"], 2, "20:00", "21:30", "online"),
            (u["algo.tutor@nastavnik.local"], 7, "13:00", "15:00", "online"),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO availability_slots(tutor_id, day_of_week, start_time, end_time, format_type) VALUES (?, ?, ?, ?, ?)",
            slots_rows,
        )

        requests_data = [
            (u["student@nastavnik.local"], subj["math"], "Подготовка к профильному ЕГЭ по математике на 85+", "Подготовка к ЕГЭ", "online", 2500, "Вт и Чт после 18:00", "11 класс, пробник сейчас 64 балла. Нужно системно закрыть параметры и стереометрию.", "matched"),
            (u["student@nastavnik.local"], subj["informatics"], "Интенсив по заданиям 24–27 ЕГЭ на Python", "Подготовка к ЕГЭ", "online", 2200, "Пн и Пт вечером", "Базовый синтаксис знаю уверенно, хочу научиться решать сложные задачи второй части.", "open"),
            (u["anna.student@nastavnik.local"], subj["english"], "Разговорный английский для собеседования и IELTS", "Разговорная практика", "online", 2000, "Будни после 19:00", "Текущий уровень B1+, нужна активная разговорная практика и разбор эссе.", "matched"),
            (u["denis.student@nastavnik.local"], subj["physics"], "Подтянуть механику и электричество к ОГЭ", "Подготовка к ОГЭ", "online", 1800, "Ср и Сб", "9 класс, есть пробелы в оформлении расчётных задач и лабораторных.", "open"),
            (u["polina.student@nastavnik.local"], subj["chemistry"], "Подготовка к ЕГЭ по химии для поступления в медвуз", "Подготовка к ЕГЭ", "online", 1900, "Вт, Пт в 17:00", "Нужно разобрать органические цепочки и расчётные задачи 34 номера.", "matched"),
            (u["ivan.student@nastavnik.local"], subj["cpp-algo"], "Подготовка к региональному этапу олимпиады по информатике", "Олимпиады и поступление", "online", 2400, "Выходные днём", "Уверенно пишу на C++, хочу разобрать графы, деревья отрезков и ДП.", "open"),
            (u["sofia.student@nastavnik.local"], subj["russian"], "Отработка сочинения ЕГЭ и сложной пунктуации", "Подготовка к ЕГЭ", "both", 1600, "Пн, Чт 17:30", "11 класс, нужна еженедельная проверка сочинений по критериям ФИПИ.", "matched"),
            (u["kirill.student@nastavnik.local"], subj["history"], "Системное повторение истории России XX века", "Подготовка к ЕГЭ", "online", 1500, "Ср, Вс", "Нужна помощь с причинно-следственными связями и заданиями по картам.", "open"),
            (u["anna.student@nastavnik.local"], subj["german"], "Немецкий язык с уровня A2 до B2", "Профессиональные навыки", "online", 2100, "Утро или вечер", "Планирую стажировку в Германии, нужен структурированный курс.", "open"),
            (u["denis.student@nastavnik.local"], subj["geography"], "Подготовка к ОГЭ по географии за 3 месяца", "Подготовка к ОГЭ", "online", 1300, "По выходным", "Нужно научиться быстро работать с атласами и климатическими диаграммами.", "open"),
            (u["polina.student@nastavnik.local"], subj["biology"], "Ботаника и генетика для ЕГЭ", "Подготовка к ЕГЭ", "online", 1700, "По договорённости", "Заявка закрыта после прохождения интенсивного блока.", "closed"),
            (u["ivan.student@nastavnik.local"], subj["french"], "Разговорный французский для начинающих", "Разговорная практика", "online", 1900, "Пт вечером", "Хочу освоить базу произношения и простые диалоги для путешествий.", "open"),
        ]
        req_ids = {}
        for row in requests_data:
            existing = conn.execute("SELECT id FROM learning_requests WHERE student_id = ? AND title = ?", (row[0], row[2])).fetchone()
            if existing:
                req_ids[row[2]] = existing["id"]
            else:
                cur = conn.execute(
                    """
                    INSERT INTO learning_requests(
                        student_id, subject_id, title, goal, preferred_format,
                        budget_per_hour, schedule_note, details, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    row,
                )
                req_ids[row[2]] = cur.lastrowid

        offers_data = [
            (req_ids["Подготовка к профильному ЕГЭ по математике на 85+"], u["math.tutor@nastavnik.local"], 2400, "Проведём диагностику и закроем все темы второй части по индивидуальному плану.", "accepted"),
            (req_ids["Подготовка к профильному ЕГЭ по математике на 85+"], u["phys.tutor@nastavnik.local"], 1700, "Помогу подтянуть алгебру и задачи с прикладным содержанием.", "declined"),
            (req_ids["Интенсив по заданиям 24–27 ЕГЭ на Python"], u["it.tutor@nastavnik.local"], 2100, "Разберём шаблоны 24–27 заданий на Python, проверим скорость решений и краевые случаи.", "pending"),
            (req_ids["Интенсив по заданиям 24–27 ЕГЭ на Python"], u["algo.tutor@nastavnik.local"], 2000, "Подготовлю конспект по эффективным алгоритмам и динамическому программированию.", "pending"),
            (req_ids["Разговорный английский для собеседования и IELTS"], u["eng.tutor@nastavnik.local"], 1900, "Занятия полностью на английском: мок-интервью, разбор IELTS Speaking и Writing.", "accepted"),
            (req_ids["Подтянуть механику и электричество к ОГЭ"], u["phys.tutor@nastavnik.local"], 1500, "Отработаем расчётные задачи, схемы цепей и оформление лабораторных работ ОГЭ.", "pending"),
            (req_ids["Подготовка к ЕГЭ по химии для поступления в медвуз"], u["chem.tutor@nastavnik.local"], 1700, "Пройдём всю органику, цепочки превращений и алгоритм решения 34 задачи.", "accepted"),
            (req_ids["Подготовка к региональному этапу олимпиады по информатике"], u["algo.tutor@nastavnik.local"], 2200, "Разберём графы, ДО, ДП по подотрезкам и прорешаем прошлые региональные туры.", "pending"),
            (req_ids["Отработка сочинения ЕГЭ и сложной пунктуации"], u["rus.tutor@nastavnik.local"], 1500, "Каждую неделю пишем и проверяем сочинение по актуальным критериям ФИПИ.", "accepted"),
            (req_ids["Системное повторение истории России XX века"], u["hist.tutor@nastavnik.local"], 1400, "Составим ленту времени, проработаем карты и аргументацию второй части.", "pending"),
            (req_ids["Немецкий язык с уровня A2 до B2"], u["ger.tutor@nastavnik.local"], 2000, "Интенсив по грамматике B1–B2, аудированию и академическому письму.", "pending"),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO tutor_offers(request_id, tutor_id, proposed_rate, study_plan, status) VALUES (?, ?, ?, ?, ?)",
            offers_data,
        )

        if conn.execute("SELECT COUNT(*) FROM lessons").fetchone()[0] < 10:
            lessons_data = [
                (u["student@nastavnik.local"], u["math.tutor@nastavnik.local"], subj["math"], req_ids["Подготовка к профильному ЕГЭ по математике на 85+"], "2026-12-10", "18:00", 60, "online", "Онлайн-комната НаставникПро", 2400, 0, "completed", "Прорешать 8 задач с параметром", "Отличная динамика, освоили графический метод."),
                (u["student@nastavnik.local"], u["math.tutor@nastavnik.local"], subj["math"], req_ids["Подготовка к профильному ЕГЭ по математике на 85+"], "2026-12-24", "18:00", 60, "online", "Онлайн-комната НаставникПро", 2400, 0, "confirmed", "Подготовить вопросы по стереометрии", ""),
                (u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"], subj["english"], req_ids["Разговорный английский для собеседования и IELTS"], "2026-12-12", "19:00", 60, "online", "Онлайн-комната НаставникПро", 1900, 0, "completed", "Написать эссе 250 слов по теме образования", "Уверенная речь, исправили артикли и связки."),
                (u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"], subj["english"], req_ids["Разговорный английский для собеседования и IELTS"], "2026-12-25", "19:00", 60, "online", "Онлайн-комната НаставникПро", 1900, 0, "scheduled", "", ""),
                (u["polina.student@nastavnik.local"], u["chem.tutor@nastavnik.local"], subj["chemistry"], req_ids["Подготовка к ЕГЭ по химии для поступления в медвуз"], "2026-12-11", "17:00", 90, "online", "Онлайн-комната НаставникПро", 2550, 0, "completed", "Выполнить цепочку реакций алканы–спирты", "Хорошо разобрали реакции окисления."),
                (u["sofia.student@nastavnik.local"], u["rus.tutor@nastavnik.local"], subj["russian"], req_ids["Отработка сочинения ЕГЭ и сложной пунктуации"], "2026-12-13", "17:30", 60, "offline", "Очно (Москва)", 1500, 0, "completed", "Написать сочинение по тексту К. Паустовского", "Структура комментария выстроена верно."),
                (u["denis.student@nastavnik.local"], u["phys.tutor@nastavnik.local"], subj["physics"], None, "2026-12-14", "17:00", 60, "online", "Онлайн-комната НаставникПро", 1500, 0, "completed", "Задачи на законы Ньютона №1–10", "Разобрали проекции сил на оси."),
                (u["ivan.student@nastavnik.local"], u["it.tutor@nastavnik.local"], subj["informatics"], None, "2026-12-15", "19:00", 90, "online", "Онлайн-комната НаставникПро", 3150, 0, "completed", "Решить 5 задач №26 с сортировкой", "Код стал чище и быстрее."),
                (u["kirill.student@nastavnik.local"], u["hist.tutor@nastavnik.local"], subj["history"], None, "2026-12-16", "16:00", 60, "online", "Онлайн-комната НаставникПро", 1400, 0, "completed", "Повторить реформы Александра II", "Хорошее знание дат и терминов."),
                (u["anna.student@nastavnik.local"], u["ger.tutor@nastavnik.local"], subj["german"], None, "2026-12-17", "19:00", 60, "online", "Онлайн-комната НаставникПро", 2000, 0, "completed", "Прочитать статью и выписать глаголы с управлением", "Прогресс в устной речи."),
                (u["ivan.student@nastavnik.local"], u["algo.tutor@nastavnik.local"], subj["cpp-algo"], None, "2026-12-26", "14:00", 90, "online", "Онлайн-комната НаставникПро", 3300, 0, "confirmed", "", ""),
                (u["denis.student@nastavnik.local"], u["it.tutor@nastavnik.local"], subj["informatics"], None, "2026-12-27", "18:00", 60, "online", "Онлайн-комната НаставникПро", 500, 1, "scheduled", "", ""),
                (u["polina.student@nastavnik.local"], u["chem.tutor@nastavnik.local"], subj["biology"], None, "2026-12-18", "17:00", 60, "online", "Онлайн-комната НаставникПро", 1600, 0, "cancelled", "", "Перенос по просьбе ученика"),
                (u["sofia.student@nastavnik.local"], u["hist.tutor@nastavnik.local"], subj["social"], None, "2026-12-28", "16:00", 60, "online", "Онлайн-комната НаставникПро", 1300, 0, "scheduled", "", ""),
            ]
            lesson_ids = []
            for row in lessons_data:
                cur = conn.execute(
                    """
                    INSERT INTO lessons(
                        student_id, tutor_id, subject_id, request_id, scheduled_date, scheduled_time,
                        duration_min, format_type, meeting_place, price, is_trial, status, homework_note, tutor_summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    row,
                )
                lesson_ids.append(cur.lastrowid)

            msgs = [
                (lesson_ids[0], u["student@nastavnik.local"], "Здравствуйте! Прикрепил решённый пробник перед занятием."),
                (lesson_ids[0], u["math.tutor@nastavnik.local"], "Добрый день! Проверил работу — сегодня начнём с 18 задания."),
                (lesson_ids[1], u["math.tutor@nastavnik.local"], "Жду вас в четверг в 18:00, подготовил подборку по стереометрии."),
                (lesson_ids[2], u["anna.student@nastavnik.local"], "Спасибо за разбор IELTS Speaking, стало намного спокойнее говорить!"),
                (lesson_ids[2], u["eng.tutor@nastavnik.local"], "Отличная работа, на следующем уроке разберём эссе."),
                (lesson_ids[4], u["chem.tutor@nastavnik.local"], "Отправила таблицу качественных реакций, повторите к следующему занятию."),
                (lesson_ids[5], u["sofia.student@nastavnik.local"], "Спасибо! Написала черновик сочинения по новому тексту."),
                (lesson_ids[6], u["phys.tutor@nastavnik.local"], "Задачи решены верно, на следующем занятии перейдём к законам сохранения."),
                (lesson_ids[7], u["it.tutor@nastavnik.local"], "Отличный темп! Дома потренируйте работу со словарями в 26 задании."),
                (lesson_ids[8], u["kirill.student@nastavnik.local"], "Карты стали понятнее, спасибо за конспект."),
            ]
            conn.executemany("INSERT INTO lesson_messages(lesson_id, sender_id, body) VALUES (?, ?, ?)", msgs)

            revs = [
                (lesson_ids[0], u["student@nastavnik.local"], u["math.tutor@nastavnik.local"], 5, 5, "За одно занятие перестал бояться задач с параметром. Очень чёткая подача."),
                (lesson_ids[2], u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"], 5, 5, "Живой урок полностью на английском, много полезной лексики для интервью."),
                (lesson_ids[4], u["polina.student@nastavnik.local"], u["chem.tutor@nastavnik.local"], 5, 5, "Наталья прекрасно объясняет сложные органические цепочки."),
                (lesson_ids[5], u["sofia.student@nastavnik.local"], u["rus.tutor@nastavnik.local"], 5, 4, "Полезный разбор критериев сочинения ЕГЭ, сразу видны слабые места."),
                (lesson_ids[6], u["denis.student@nastavnik.local"], u["phys.tutor@nastavnik.local"], 5, 5, "Наконец-то понял динамику и расстановку сил на наклонной плоскости."),
                (lesson_ids[7], u["ivan.student@nastavnik.local"], u["it.tutor@nastavnik.local"], 5, 5, "Максим показал, как оптимизировать перебор на Python в 10 раз."),
                (lesson_ids[8], u["kirill.student@nastavnik.local"], u["hist.tutor@nastavnik.local"], 4, 5, "Структурированный материал и удобные схемы по датам."),
                (lesson_ids[9], u["anna.student@nastavnik.local"], u["ger.tutor@nastavnik.local"], 5, 5, "Ирина отлично ставит произношение и даёт актуальные материалы."),
            ]
            conn.executemany(
                "INSERT OR IGNORE INTO reviews(lesson_id, student_id, tutor_id, rating, clarity_score, comment) VALUES (?, ?, ?, ?, ?, ?)",
                revs,
            )

        favs = [
            (u["student@nastavnik.local"], u["math.tutor@nastavnik.local"]),
            (u["student@nastavnik.local"], u["it.tutor@nastavnik.local"]),
            (u["anna.student@nastavnik.local"], u["eng.tutor@nastavnik.local"]),
            (u["anna.student@nastavnik.local"], u["ger.tutor@nastavnik.local"]),
            (u["denis.student@nastavnik.local"], u["phys.tutor@nastavnik.local"]),
            (u["denis.student@nastavnik.local"], u["it.tutor@nastavnik.local"]),
            (u["polina.student@nastavnik.local"], u["chem.tutor@nastavnik.local"]),
            (u["ivan.student@nastavnik.local"], u["algo.tutor@nastavnik.local"]),
            (u["ivan.student@nastavnik.local"], u["it.tutor@nastavnik.local"]),
            (u["sofia.student@nastavnik.local"], u["rus.tutor@nastavnik.local"]),
            (u["kirill.student@nastavnik.local"], u["hist.tutor@nastavnik.local"]),
        ]
        conn.executemany("INSERT OR IGNORE INTO saved_tutors(student_id, tutor_id) VALUES (?, ?)", favs)

        if conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] < 6:
            notifs = [
                (u["student@nastavnik.local"], "Новое предложение по заявке", "Максим Громов откликнулся на вашу заявку по Python ЕГЭ.", "/requests", 0),
                (u["student@nastavnik.local"], "Занятие подтверждено", "Дмитрий Орлов подтвердил урок на 24 декабря в 18:00.", "/cabinet", 0),
                (u["math.tutor@nastavnik.local"], "Новый отзыв 5★", "Артём Кузнецов оставил отзыв о проведённом занятии.", "/cabinet", 1),
                (u["denis.student@nastavnik.local"], "Отклик репетитора", "Сергей Белов предложил план подготовки к ОГЭ по физике.", "/requests", 0),
                (u["ivan.student@nastavnik.local"], "Урок подтверждён", "Никита Егоров подтвердил олимпиадное занятие на 26 декабря.", "/cabinet", 0),
                (u["rus.tutor@nastavnik.local"], "Проверка анкеты", "Ваш профиль находится на проверке диплома у администратора.", "/cabinet", 0),
                (u["algo.tutor@nastavnik.local"], "Проверка анкеты", "Прикрепите скан диплома для ускорения верификации.", "/cabinet", 0),
                (u["anna.student@nastavnik.local"], "Новое сообщение в чате", "Ольга Лебедева отправила домашнее задание по IELTS.", "/cabinet", 1),
            ]
            conn.executemany(
                "INSERT INTO notifications(user_id, title, body, link_url, is_read) VALUES (?, ?, ?, ?, ?)",
                notifs,
            )

if __name__ == "__main__":
    seed()
