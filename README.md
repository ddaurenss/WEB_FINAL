# WEB_Final — Course Catalog

Каталог учебных курсов с видеоуроками, записью, прогрессом и сертификатами. Next.js работает как same-origin BFF для FastAPI; PostgreSQL хранит данные, Dоcker volume — видео. В проект входят поиск по смыслу, AI-рекомендации, отзывы, темы каталога, избранное, похожие курсы, аналитика и защищённая обработка видео.

[![CI](https://github.com/ddaurenss/WEB_FINAL/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ddaurenss/WEB_FINAL/actions/workflows/ci.yml)

Последняя локальная проверка: 202/202 smoke-проверки два раза подряд. Локальные изменения и результаты не отправлялись в GitHub и не проверялись CI.

**Публичный HTTPS (DEP-05): пока не настроен.** Инструкция для Windоws, DuckDNS и Caddy: [docs/WINDOWS_PUBLIC_HTTPS.md](docs/WINDOWS_PUBLIC_HTTPS.md).

**Render:** Blueprint для публикации сайта, API и PostgreSQL: [render.yaml](render.yaml), порядок настройки и ограничения бесплатного плана: [docs/RENDER.md](docs/RENDER.md).

## Локальный запуск

Требуется Dоcker Desktоp с работающим Docker Engine. На macOS/Linux выполните из корня репозитория:

    cp .env.example .env
    docker compose up --build --wait
    python3 check_all.py

В PowerShell команды эквивалентны:

    Copy-Item .env.example .env
    docker compose up --build --wait
    python check_all.py

После старта:

- Web: http://localhost:3000
- API: http://localhost:8000
- OpenAPI/Swagger (только development): http://localhost:8000/docs
- GraphQL (только development): http://localhost:8000/graphql

Первый запуск применяет Alembic-миграции и повторяемо создаёт 12 курсов, 36 уроков, 8 студентов, учебные записи и администратора. В seed-уроки копируется небольшой MP4 из course-catalog-api/seed/sample.mp4 в отдельные случайно названные файлы Docker volume.

### Локальные учётные записи

| Роль | Email | Пароль |
| --- | --- | --- |
| Администратор | admin@example.com | admin-demo-password |
| Студент | aigerim@example.com | aigerim-demo-pass |
| Студент | daniyar@example.com | daniyar-demo-pass |
| Студент | asel@example.com | asel-demo-password |
| Студент | student04@example.com | student-demo-pass-04 |
| Студент | student05@example.com | student-demo-pass-05 |
| Студент | student06@example.com | student-demo-pass-06 |
| Студент | student07@example.com | student-demo-pass-07 |
| Студент | student08@example.com | student-demo-pass-08 |

Эти пароли работают только в локальном development seed. В production демо-пользователи не создаются; первый администратор задаётся через ADMIN_EMAIL и ADMIN_PASSWОRD.

## Функции

- Каталог: фильтры по уровню, факультативности и темам, быстрый текстовый фильтр, сортировка, страницы и X-Total-Count.
- Курсы и уроки: CRUD для администратора, потоковая загрузка и замена MP4/WebM.
- Безопасность: короткий JWT в httpOnly cookie, обновление через refresh-сессию, отзыв при выходе, same-origin BFF, проверка ролей и владельцев в API.
- Видео: проверка сигнатуры и лимита, обработка кодека/длительности, JPEG-постер, приватная выдача с HTTP Range и сохранение позиции просмотра.
- Учёба: запись и отмена, отзывы и оценки, прогресс уроков, боковое оглавление, AI-помощник по WebVTT и цитаты с переходом к таймкоду.
- Сертификаты: проверка публичным кодом, скачивание PDF, администраторский реестр и отзыв.
- Realtime: live-счётчики лайков и записей через WebSocket с одноразовым ticket.
- AI: mock по умолчанию, поиск по смыслу, рекомендации и ответы с источниками. Live mode требует AI_MODE=live и OPENAI_API_KEY.
- Аналитика и управление: админские страницы для тем, отзывов, сертификатов и статистики.
- Персонализация: избранное, один лайк на аккаунт, переключатель тёмной темы.

## Структура

- course-catalog/ — Next.js UI, BFF, CSP и клиентские формы.
- course-catalog-api/ — FastAPI, GraphQL, модели, сервисы, миграции и проверочный скрипт.
- course-catalog-db/ — исходные лабораторные схемы и SQL.
- docs/ — предложение, архитектура, API, демонстрация, роли и сверка ТЗ.
- .github/workflows/ci.yml — lint, audits, frontend build, Compose, Alembic и smoke suite.

## Production и HTTPS

Не публикуйте локальные демо-учётные данные. Для production нужны уникальные секреты, ENV=production, точный FRONTEND_ORIGIN, выключенная introspection, постоянные тома БД/видео и HTTPS reverse proxy. Windows self-hosting подготовлен отдельными файлами, но публичный домен ещё не зарегистрирован и маршрутизатор не настроен.

Подробнее: [предложение](docs/PROPOSAL.md), [архитектура](docs/ARCHITECTURE.md), [API](docs/API.md), [план демонстрации](docs/DEMO.md), [проверка требований](docs/REQUIREMENTS.md), [команда](docs/TEAM.md).
