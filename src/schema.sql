PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash   TEXT NOT NULL,
    full_name       TEXT NOT NULL CHECK(length(trim(full_name)) BETWEEN 2 AND 120),
    phone           TEXT NOT NULL DEFAULT '',
    city            TEXT NOT NULL DEFAULT 'Москва',
    role            TEXT NOT NULL CHECK(role IN ('student', 'tutor', 'admin')),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS subjects (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    slug            TEXT NOT NULL UNIQUE,
    direction       TEXT NOT NULL CHECK(direction IN ('Школьная программа', 'ОГЭ и ЕГЭ', 'Иностранные языки', 'IT и олимпиады')),
    description     TEXT NOT NULL DEFAULT '',
    icon_code       TEXT NOT NULL DEFAULT 'book',
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS tutor_profiles (
    user_id             INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    headline            TEXT NOT NULL DEFAULT '',
    education           TEXT NOT NULL DEFAULT '',
    degree_info         TEXT NOT NULL DEFAULT '',
    bio                 TEXT NOT NULL DEFAULT '',
    experience_years    INTEGER NOT NULL DEFAULT 0 CHECK(experience_years BETWEEN 0 AND 55),
    teaching_format     TEXT NOT NULL DEFAULT 'online' CHECK(teaching_format IN ('online', 'offline', 'both')),
    hourly_rate         INTEGER NOT NULL DEFAULT 1500 CHECK(hourly_rate BETWEEN 300 AND 25000),
    trial_price         INTEGER NOT NULL DEFAULT 0 CHECK(trial_price >= 0),
    is_verified         INTEGER NOT NULL DEFAULT 0 CHECK(is_verified IN (0, 1)),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tutor_subjects (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE CASCADE,
    subject_id      INTEGER NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    level_label     TEXT NOT NULL CHECK(level_label IN ('Начальная школа', '5–9 класс / ОГЭ', '10–11 класс / ЕГЭ', 'ВУЗ и взрослые')),
    rate_per_hour   INTEGER NOT NULL CHECK(rate_per_hour BETWEEN 300 AND 25000),
    UNIQUE(tutor_id, subject_id, level_label)
);

CREATE TABLE IF NOT EXISTS availability_slots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE CASCADE,
    day_of_week     INTEGER NOT NULL CHECK(day_of_week BETWEEN 1 AND 7),
    start_time      TEXT NOT NULL,
    end_time        TEXT NOT NULL,
    format_type     TEXT NOT NULL DEFAULT 'online' CHECK(format_type IN ('online', 'offline')),
    is_available    INTEGER NOT NULL DEFAULT 1 CHECK(is_available IN (0, 1)),
    UNIQUE(tutor_id, day_of_week, start_time)
);

CREATE TABLE IF NOT EXISTS learning_requests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id      INTEGER NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    title           TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 5 AND 160),
    goal            TEXT NOT NULL CHECK(goal IN ('Подготовка к ЕГЭ', 'Подготовка к ОГЭ', 'Повышение успеваемости', 'Разговорная практика', 'Олимпиады и поступление', 'Профессиональные навыки')),
    preferred_format TEXT NOT NULL DEFAULT 'online' CHECK(preferred_format IN ('online', 'offline', 'both')),
    budget_per_hour INTEGER NOT NULL CHECK(budget_per_hour BETWEEN 300 AND 25000),
    schedule_note   TEXT NOT NULL DEFAULT '',
    details         TEXT NOT NULL CHECK(length(trim(details)) BETWEEN 15 AND 3000),
    status          TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'matched', 'closed')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tutor_offers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      INTEGER NOT NULL REFERENCES learning_requests(id) ON DELETE CASCADE,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE CASCADE,
    proposed_rate   INTEGER NOT NULL CHECK(proposed_rate BETWEEN 300 AND 25000),
    study_plan      TEXT NOT NULL CHECK(length(trim(study_plan)) BETWEEN 15 AND 2000),
    status          TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'accepted', 'declined')),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(request_id, tutor_id)
);

CREATE TABLE IF NOT EXISTS lessons (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE RESTRICT,
    subject_id      INTEGER NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    request_id      INTEGER REFERENCES learning_requests(id) ON DELETE SET NULL,
    scheduled_date  TEXT NOT NULL,
    scheduled_time  TEXT NOT NULL,
    duration_min    INTEGER NOT NULL DEFAULT 60 CHECK(duration_min IN (45, 60, 90, 120)),
    format_type     TEXT NOT NULL DEFAULT 'online' CHECK(format_type IN ('online', 'offline')),
    meeting_place   TEXT NOT NULL DEFAULT 'Онлайн-класс НаставникПро',
    price           INTEGER NOT NULL CHECK(price >= 0),
    is_trial        INTEGER NOT NULL DEFAULT 0 CHECK(is_trial IN (0, 1)),
    status          TEXT NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled', 'confirmed', 'completed', 'cancelled')),
    homework_note   TEXT NOT NULL DEFAULT '',
    tutor_summary   TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK(student_id <> tutor_id)
);

CREATE TABLE IF NOT EXISTS lesson_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id       INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    sender_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    body            TEXT NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 3000),
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id       INTEGER NOT NULL UNIQUE REFERENCES lessons(id) ON DELETE RESTRICT,
    student_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE RESTRICT,
    rating          INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    clarity_score   INTEGER NOT NULL DEFAULT 5 CHECK(clarity_score BETWEEN 1 AND 5),
    comment         TEXT NOT NULL DEFAULT '' CHECK(length(comment) <= 1500),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK(student_id <> tutor_id)
);

CREATE TABLE IF NOT EXISTS saved_tutors (
    student_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tutor_id        INTEGER NOT NULL REFERENCES tutor_profiles(user_id) ON DELETE CASCADE,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY(student_id, tutor_id),
    CHECK(student_id <> tutor_id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           TEXT NOT NULL,
    body            TEXT NOT NULL,
    link_url        TEXT NOT NULL DEFAULT '',
    is_read         INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0, 1)),
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tutor_subjects_subject ON tutor_subjects(subject_id);
CREATE INDEX IF NOT EXISTS idx_learning_requests_status ON learning_requests(status, subject_id);
CREATE INDEX IF NOT EXISTS idx_lessons_student ON lessons(student_id, status);
CREATE INDEX IF NOT EXISTS idx_lessons_tutor ON lessons(tutor_id, status);
CREATE INDEX IF NOT EXISTS idx_reviews_tutor ON reviews(tutor_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);
