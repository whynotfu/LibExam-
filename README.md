# Электронная библиотека

АИС «Электронная библиотека» — курсовая работа.  
Группа 241-327, Дубина А.А.

## Стек

- Python 3.12 + Flask
- PostgreSQL 16
- Bootstrap 5, EasyMDE (Markdown-редактор)
- Docker / Docker Compose

## Запуск

```bash
cp .env.example .env      # заполнить своими значениями
docker compose -p library up -d
```

Приложение будет доступно на **http://localhost:5000**

## Команды

```bash
# Остановить
docker compose -p library down

# Логи
docker compose -p library logs -f

# Пересобрать после изменений в коде
docker compose -p library up -d --build

# Полный сброс (удалить данные БД и обложки)
docker compose -p library down -v
```

## Тестовые пользователи

| Логин   | Пароль      | Роль           | Возможности |
|---------|-------------|----------------|-------------|
| `admin` | `password123` | Администратор | Добавляет/удаляет книги, управляет заявками на роль |
| `moder` | `password123` | Модератор     | Редактирует книги, одобряет/отклоняет рецензии |
| `user1` | `password123` | Пользователь  | Пишет рецензии, может запросить повышение роли |

Новые пользователи регистрируются через `/register` с ролью «пользователь».

## Структура проекта

```
├── app.py               # точка входа Flask
├── auth.py              # /login, /logout, /register, /request-role
├── books.py             # каталог, добавление, редактирование, удаление книг
├── reviews.py           # рецензии, /my-reviews
├── moderation.py        # модерация рецензий (Вариант 1)
├── admin.py             # заявки на смену роли
├── models.py            # класс User (flask-login)
├── db.py                # подключение к PostgreSQL
├── config.py            # настройки приложения
├── schema.sql           # схема БД
├── init_db.py           # первичная инициализация БД
├── seed_books.py        # тестовые данные (15 книг)
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── templates/
    ├── base.html
    ├── login.html / register.html / request_role.html
    ├── books/           # index, view, add, edit
    ├── reviews/         # add, my_reviews
    ├── moderation/      # list, view
    └── admin/           # role_requests
```
