# WEB_Final — Course Catalog

Каталог учебных курсов с видеоуроками, записью, личным прогрессом, realtime-счётчиками, смысловым поиском и AI-рекомендациями. Next.js работает как same-origin BFF для FastAPI API; PostgreSQL хранит данные, отдельный Docker volume хранит видео.

## Запуск и проверка

Требуется Docker Desktop или OrbStack с запущенным Docker Engine. Из корня репозитория выполните три команды:

```bash
cp .env.example .env
docker compose up --build --wait
python3 check_all.py
```

После успешного запуска:

- Web: http://localhost:3000
- API: http://localhost:8000
- OpenAPI/Swagger (dev): http://localhost:8000/docs
- GraphQL (dev): http://localhost:8000/graphql

Первый запуск применяет Alembic миграции и повторяемо создаёт 12 курсов, 36 видеоуроков, 8 студентов, учебные записи, один частично пройденный курс и администратора. В каждый seed-урок копируется небольшой локальный MP4 из `course-catalog-api/seed/sample.mp4`; для каждого урока генерируется отдельное случайное имя в volume.

### Локальные учётные записи

| Роль | Email | Пароль |
| --- | --- | --- |
| Администратор | `admin@example.com` | `admin-demo-password` |
| Студент | `aigerim@example.com` | `aigerim-demo-pass` |
| Студент | `daniyar@example.com` | `daniyar-demo-pass` |
| Студент | `asel@example.com` | `asel-demo-password` |
| Студент | `student04@example.com` | `student-demo-pass-04` |
| Студент | `student05@example.com` | `student-demo-pass-05` |
| Студент | `student06@example.com` | `student-demo-pass-06` |
| Студент | `student07@example.com` | `student-demo-pass-07` |
| Студент | `student08@example.com` | `student-demo-pass-08` |

Эти данные предназначены только для локального Compose окружения. В production seed пользователей и курсов отключён; первый администратор задаётся через `ADMIN_EMAIL` и `ADMIN_PASSWORD`.

## Функции

- Фильтры каталога по уровню и факультативности, сортировка, страницы и `X-Total-Count`.
- CRUD курсов, уроков и потоковая загрузка/замена видео в панели администратора.
- JWT access token в httpOnly cookie; роли и доступ к данным проверяются повторно API.
- Видео с проверкой MP4/WebM сигнатуры, лимитом размера, HTTP Range и приватным no-store кешем.
- Запись и отмена записи без перезагрузки; живые счётчики лайков и записей.
- ГрафQL учебный план с прогрессом; повторное прохождение и продолжение со следующего урока.
- Интерфейс прохождения курса с боковым списком уроков и отметками; сертификат создаётся после последнего завершённого видеоурока и публично проверяется по коду на `/verify`.
- Mock AI по умолчанию; semantic search, рекомендации и ответы с источниками. `docker compose exec -T api python reindex.py` пересчитывает недостающие и устаревшие векторы. Live AI требует `AI_MODE=live` и `OPENAI_API_KEY`.
- Избранное студентов и похожие курсы.

## Структура

- `course-catalog/` — Next.js UI, BFF, CSP, Server Actions и клиентские формы.
- `course-catalog-api/` — FastAPI, GraphQL, модели, сервисный слой, миграции и smoke suite.
- `course-catalog-db/` — исходные лабораторные схемы и SQL.
- `docs/` — предложение, архитектура, API, демонстрация, чек-лист и сведения о team/AI.
- `.github/workflows/ci.yml` — lint, audits, frontend build, Compose health, migration check и black-box suite.

## Конфигурация и безопасность

`.env.example` содержит локальные значения. Перед публикацией замените database и JWT secret, выставьте точный `FRONTEND_ORIGIN`, установите `ENV=production`, `GRAPHQL_INTROSPECTION=false`, HTTPS/WSS URLs и production admin credentials. Production режим сам выключает Swagger, Redoc, OpenAPI и introspection. Demo данные создаются только при `ENV` отличном от `production`.

Compose хранит PostgreSQL и видео в именованных томах; порт базы наружу не публикуется. Обычная остановка: `docker compose down`. Удаление локальных данных: `docker compose down -v`.

Подробности: [предложение проекта](docs/PROPOSAL.md), [архитектура](docs/ARCHITECTURE.md), [API](docs/API.md), [7-минутная демонстрация](docs/DEMO.md), [сверка требований](docs/REQUIREMENTS.md), [командные роли](docs/TEAM.md).
