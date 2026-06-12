-- Электронная библиотека — схема БД для PostgreSQL (Вариант 1)

-- Роли пользователей
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    description TEXT NOT NULL
);

-- Пользователи
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    login VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    middle_name VARCHAR(100),
    role_id INT NOT NULL REFERENCES roles(id)
);

-- Жанры
CREATE TABLE IF NOT EXISTS genres (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

-- Книги
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    year SMALLINT NOT NULL,
    publisher VARCHAR(255) NOT NULL,
    author VARCHAR(255) NOT NULL,
    pages INT NOT NULL
);

-- Связь книги — жанры (многие ко многим)
CREATE TABLE IF NOT EXISTS book_genres (
    book_id INT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    genre_id INT NOT NULL REFERENCES genres(id),
    PRIMARY KEY (book_id, genre_id)
);

-- Обложки книг
CREATE TABLE IF NOT EXISTS covers (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    md5_hash VARCHAR(32) NOT NULL,
    book_id INT NOT NULL REFERENCES books(id) ON DELETE CASCADE
);

-- Заявки на смену роли
CREATE TABLE IF NOT EXISTS role_requests (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id),
    requested_role_id INT NOT NULL REFERENCES roles(id),
    reason TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Статусы рецензий (Вариант 1)
CREATE TABLE IF NOT EXISTS review_statuses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL
);

-- Рецензии
CREATE TABLE IF NOT EXISTS reviews (
    id SERIAL PRIMARY KEY,
    book_id INT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    user_id INT NOT NULL REFERENCES users(id),
    rating INT NOT NULL,
    text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status_id INT NOT NULL DEFAULT 1 REFERENCES review_statuses(id)
);

-- =====================
-- Начальные данные
-- =====================

INSERT INTO roles (name, description)
SELECT * FROM (VALUES
    ('администратор', 'Суперпользователь с полным доступом, включая создание и удаление книг'),
    ('модератор', 'Может редактировать данные книг и модерировать рецензии'),
    ('пользователь', 'Может оставлять рецензии на книги')
) AS v(name, description)
WHERE NOT EXISTS (SELECT 1 FROM roles);

INSERT INTO review_statuses (name)
SELECT * FROM (VALUES ('На рассмотрении'), ('Одобрена'), ('Отклонена')) AS v(name)
WHERE NOT EXISTS (SELECT 1 FROM review_statuses);

INSERT INTO genres (name)
SELECT unnest(ARRAY[
    'Фантастика','Фэнтези','Детектив','Роман','Классика',
    'Научная литература','История','Приключения','Ужасы','Биография'
])
WHERE NOT EXISTS (SELECT 1 FROM genres);

-- Тестовые пользователи (пароль: password123)
-- Хэши генерируются скриптом init_users.py
INSERT INTO users (login, password_hash, last_name, first_name, middle_name, role_id)
SELECT * FROM (VALUES
    ('admin', 'PLACEHOLDER', 'Иванов', 'Иван', 'Иванович', 1),
    ('moder', 'PLACEHOLDER', 'Петров', 'Пётр', 'Петрович',  2),
    ('user1', 'PLACEHOLDER', 'Сидорова', 'Анна', NULL,      3)
) AS v(login, password_hash, last_name, first_name, middle_name, role_id)
WHERE NOT EXISTS (SELECT 1 FROM users);
