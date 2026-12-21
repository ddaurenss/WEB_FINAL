# API и OpenAPI

В dev Compose интерактивная схема доступна на `http://localhost:8000/docs`, исходная схема — `/openapi.json`. В production оба URL отключены. FastAPI публикует summaries и модели ошибок Problem Details; публичные записи каталога не требуют Bearer, защищённые маршруты помечены OAuth2 Bearer в OpenAPI.

Next.js выступает same-origin BFF для браузера: access и refresh токены хранятся в `httpOnly` cookies, браузерские изменяющие запросы проверяют `Origin`, а BFF не передаёт JWT в URL.

## REST

| Метод и путь | Доступ | Назначение / тело |
| --- | --- | --- |
| `GET /health` | Публично | Проверка процесса и соединения с PostgreSQL |
| `GET /courses` | Публично | Каталог; фильтры `level`, `is_elective`, `tag`, текстовый `q`, сортировка, страницы и `X-Total-Count` |
| `GET /courses/{course_id}` | Публично | Курс, число уроков, длительность, записи, видимые оценки и теги |
| `GET /courses/{course_id}/lessons` | Публичный список | Уроки с обработанным видео; администратор видит черновики и состояние обработки |
| `GET /courses/{course_id}/similar` | Публично | До 10 похожих курсов по embeddings, без текущего курса |
| `GET /tags` | Публично | Теги для каталога и фильтров |
| `POST /auth/register` | Публично | `{name,email,password}`, пароль 15–128 символов; создаёт студента и refresh-сессию |
| `POST /auth/login` | Публично | OAuth2 form fields `username`, `password`; access JWT, refresh token и rate limit |
| `POST /auth/refresh` | Refresh token | Выдаёт свежий короткоживущий access JWT для действующей сессии |
| `POST /auth/logout` | Refresh token | Отзывает сессию; ранее выпущенные access JWT больше не принимаются |
| `GET /me` | Bearer | Текущий пользователь и роль |
| `POST /courses`, `PUT /courses/{course_id}` | Администратор | Создать или изменить курс |
| `DELETE /courses/{course_id}` | Администратор | Удалить курс без активных записей и его файлы после commit |
| `POST /courses/{course_id}/like`, `DELETE /courses/{course_id}/like` | Bearer | Поставить или убрать один лайк на аккаунт |
| `GET /courses/{course_id}/like` | Bearer | Состояние личного лайка и счётчик |
| `POST /enrollments` | Студент — себя; администратор — любой студент | Запись на курс, `409` на дубликат |
| `DELETE /enrollments/{enrollment_id}` | Владелец или администратор | Отмена записи и live-событие |
| `GET /students/{id}` и `/students/{id}/enrollments` | Владелец или администратор | Профиль и список записей |
| `GET /enrollments` | Администратор | Все записи |
| `POST /courses/{course_id}/lessons` | Администратор | Создать черновик урока; отсутствующая позиция ставится в конец |
| `PUT /lessons/{lesson_id}`, `DELETE /lessons/{lesson_id}` | Администратор | Изменить или удалить урок, видео и постер |
| `PUT /lessons/{lesson_id}/video` | Администратор | Потоковая MP4/WebM загрузка; сервер проверяет сигнатуру и размер, затем кодек, длительность и создаёт постер |
| `GET /lessons/{lesson_id}` | Записанный студент, preview или администратор | Метаданные урока без файлового пути |
| `GET /lessons/{lesson_id}/video` | Записанный студент, preview или администратор | Защищённый поток с `Accept-Ranges`, `200`, `206` и `416` |
| `GET /lessons/{lesson_id}/poster` | Записанный студент, preview или администратор | Защищённый JPEG-постер |
| `GET /lessons/{lesson_id}/position`, `PUT /lessons/{lesson_id}/position` | Записанный студент | Получить или сохранить позицию просмотра в секундах |
| `PUT /lessons/{lesson_id}/progress` | Записанный студент | `{completed: true/false}`; сохраняет отметку; после всех опубликованных уроков выдаёт сертификат |
| `GET /courses/{course_id}/progress` | Записанный студент | Завершённые IDs, число, %, следующий урок и сертификат |
| `GET /courses/{course_id}/reviews` | Публично | Опубликованные отзывы и оценки |
| `GET /courses/{course_id}/reviews/me`, `PUT /courses/{course_id}/reviews/me` | Записанный студент | Прочитать, добавить или изменить свой отзыв |
| `GET /admin/reviews`, `PATCH /reviews/{id}/visibility` | Администратор | Очередь отзывов и модерация видимости |
| `POST /tags`, `DELETE /tags/{id}` | Администратор | Создать или удалить тег |
| `PUT /courses/{course_id}/tags` | Администратор | Заменить набор тегов курса списком slug |
| `GET /lessons/{lesson_id}/transcript` | Администратор | Прочитать WebVTT для редактирования |
| `PUT /lessons/{lesson_id}/transcript`, `DELETE /lessons/{lesson_id}/transcript` | Администратор | Сохранить или удалить фрагменты WebVTT с embeddings |
| `POST /lessons/{lesson_id}/ask` | Записанный студент или администратор | Ответ по расшифровке урока с таймкодами и цитатами |
| `GET /certificates/me` | Студент | Действующие сертификаты текущего аккаунта |
| `POST /courses/{course_id}/certificate` | Записанный студент | Получить сертификат после завершения всех опубликованных уроков |
| `GET /certificates/{code}` | Публично | Проверить код, выпускника и курс; отозванные коды возвращают `404` |
| `GET /certificates/{code}/pdf` | Публично | Скачать PDF действующего сертификата |
| `GET /admin/certificates`, `POST /certificates/{code}/revoke` | Администратор | Реестр и отзыв сертификатов |
| `GET /admin/analytics` | Администратор | Записи, завершение курсов, оценки и средний прогресс |
| `GET /favorites` и `/favorites/{course_id}` | Студент | Личный список и состояние избранного |
| `POST /favorites/{course_id}`, `DELETE /favorites/{course_id}` | Студент | Добавить или убрать курс из избранного |
| `GET /search?q=...&limit=...` | Bearer | Семантический поиск, `q` 2–200 символов, limit 1–10 |
| `POST /ai/recommend` | Bearer | Рекомендации по интересам; mock или live |
| `POST /ai/ask` | Bearer | Ответ только по найденным курсам; при отсутствии результата — фиксированный ответ без chat completion |
| `POST /ws/ticket` | Bearer | Одноразовый ticket на 30 секунд; до пяти незатраченных ticket на пользователя |
| `WS /ws?ticket=...` | Одноразовый ticket + точный Origin | События счётчиков `course.liked`, `enrollment.created/deleted`, `course.updated`; только ping/pong от клиента |

## GraphQL

Endpoint: `POST /graphql`. Публичные query `courses`, `course`; защищённые: `me`, `student`, `students`, `enrollments` и вложенные записи. GraphQL DataLoader batch-ит lessons, course metrics и progress. В production introspection выключена независимо от переменной `GRAPHQL_INTROSPECTION`.

Пример личного плана:

```graphql
query MyCourses($id: ID!) {
  student(id: $id) {
    enrollments {
      id enrolledAt
      course { id title credits level }
      progress { completedLessonIds completedLessons totalLessons percent nextLessonId }
    }
  }
}
```

## Ошибки и заголовки

REST ошибки используют `application/problem+json` с `type`, `title`, `status`, `detail`, `instance`; ошибки валидации дополнительно возвращают список `{field,message}`. Основные статусы: `401`, `403`, `404`, `409`, `413`, `415`, `416`, `422`, `429`, `500`, `503`. Ответы API не содержат файловых путей. Видео имеет `Cache-Control: private, no-store` и `X-Content-Type-Options: nosniff`; Range ответ содержит `Content-Range` и `Accept-Ranges`.
