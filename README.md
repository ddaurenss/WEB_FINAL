# WEB_Final — Course Catalog

Каталог учебных курсов на Next.js, FastAPI, PostgreSQL и GraphQL. Проект развивает исходные лабораторные и добавляет регистрацию, роли, запись на курсы, уроки, защищённые видео с HTTP Range, прогресс обучения и WebSocket-события.

## Запуск

Требуется Docker Desktop или OrbStack с запущенным Docker Engine.

```bash
cp .env.example .env
docker compose up --build --wait
```

Frontend: http://localhost:3000 · API: http://localhost:8000 · Swagger: http://localhost:8000/docs

Run the repeatable API smoke suite from the repository root with `python check_all.py` while Compose is running.

Первый запуск применяет Alembic миграции и создаёт демо-каталог и учётные записи. Учётные записи для локальной демонстрации:

- admin@example.com / admin-demo-password
- aigerim@example.com / aigerim-demo-pass
- daniyar@example.com / daniyar-demo-pass
- asel@example.com / asel-demo-password

Пароли предназначены только для локального демо. Для публичного окружения задать отдельные секреты и учётные данные, включить production режим и выключить GraphQL introspection.

Данные PostgreSQL и загруженные видео сохраняются в именованных томах. Остановить: `docker compose down`; удалить локальные данные: `docker compose down -v`.

## Структура

- `course-catalog/` — Next.js frontend
- `course-catalog-api/` — FastAPI, Strawberry GraphQL, SQLAlchemy и Alembic
- `course-catalog-db/` — исходные лабораторные схемы и SQL
- `docs/` — архитектура и ограничения

## API кратко

`GET /courses`, `GET /courses/{id}`, `POST /auth/register`, `POST /auth/login`, `POST /enrollments`, `DELETE /enrollments/{id}`, админские CRUD курсов и уроков, upload/download видео, прогресс уроков, `POST /ws/ticket`, `/ws`.

Видео передаётся REST-запросом с телом-файлом. Поддерживаются MP4/WebM по сигнатуре и HTTP Range. Путь к видео не отдаётся клиентам.
