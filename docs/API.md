# API и OpenAPI

В dev Compose интерактивная схема доступна на `http://localhost:8000/docs`, исходная схема — `/openapi.json`. В production оба URL отключены. FastAPI публикует summaries и модели ошибок Problem Details; публичные записи каталога не требуют Bearer, защищённые отмечены OAuth2 Bearer в OpenAPI.

## REST

| Метод и путь | Доступ | Назначение / тело |
| --- | --- | --- |
| `GET /health` | Публично | Проверка процесса и соединения с PostgreSQL |
| `GET /courses` | Публично | Фильтры `level`, `is_elective`, сортировка `popular/title`, `page`, `page_size`; `X-Total-Count` |
| `GET /courses/{course_id}` | Публично | Курс, число уроков, длительность, число записей |
| `GET /courses/{course_id}/lessons` | Публичный список | Уроки с загруженным видео; администратор видит черновики и все поля |
| `GET /courses/{course_id}/similar` | Публично | До 10 семантически близких курсов, без текущего курса |
| `POST /auth/register` | Публично | `{name,email,password}`, пароль 15–128 символов; нормализованный email; `201` |
| `POST /auth/login` | Публично | OAuth2 form fields `username`, `password`; JWT, лимит попыток `429` |
| `GET /me` | Bearer | Текущий пользователь и роль |
| `POST /courses` | Администратор | Создать курс |
| `PUT /courses/{course_id}` | Администратор | Редактировать курс |
| `DELETE /courses/{course_id}` | Администратор | Удалить курс без активных записей; файлы видео удаляются после commit |
| `POST /courses/{course_id}/like` | Bearer | Увеличить лайки и опубликовать realtime событие |
| `POST /enrollments` | Студент — себя; администратор — любой student | Запись на курс, `409` на дубликат |
| `DELETE /enrollments/{enrollment_id}` | Владелец или администратор | Отмена записи и live-событие |
| `GET /students/{id}` и `/students/{id}/enrollments` | Владелец или администратор | Профиль и список записей |
| `GET /enrollments` | Администратор | Все записи |
| `POST /courses/{course_id}/lessons` | Администратор | Создать черновик урока; отсутствующая позиция ставится в конец |
| `PUT /lessons/{lesson_id}` | Администратор | Изменить текст, длительность, позицию и preview |
| `DELETE /lessons/{lesson_id}` | Администратор | Удалить урок и файл после commit |
| `PUT /lessons/{lesson_id}/video` | Администратор | Потоковое MP4/WebM тело, серверный лимит в МБ, тип определяется по сигнатуре |
| `GET /lessons/{lesson_id}` | Вошедший студент с записью/preview или администратор | Метаданные урока без пути на диске |
| `GET /lessons/{lesson_id}/video` | Вошедший студент с записью/preview или администратор | Поток, `Accept-Ranges`, `200`, `206` и `416` |
| `PUT /lessons/{lesson_id}/progress` | Записанный студент | `{completed: true/false}`; составной ключ и `completed_at`; при завершении всех видеоуроков возвращает сертификат |
| `GET /courses/{course_id}/progress` | Записанный студент | Завершённые IDs, число, %, следующий урок и выданный сертификат |
| `GET /certificates/me` | Студент | Личные сертификаты с уникальным кодом |
| `GET /certificates/{code}` | Публично | Проверить подлинность; возвращает снимок курса, выпускника и дату без email |
| `GET /favorites` и `/favorites/{course_id}` | Студент | Список/состояние избранного |
| `POST /favorites/{course_id}`, `DELETE /favorites/{course_id}` | Студент | Добавить или удалить курс |
| `GET /search?q=...&limit=...` | Bearer | Векторный поиск, `q` 2–200 символов, limit 1–10 |
| `POST /ai/recommend` | Bearer | Рекомендации по интересам; mock или live |
| `POST /ai/ask` | Bearer | Ответ только по найденным курсам; при отсутствии результата — фиксированный ответ без chat completion |
| `POST /ws/ticket` | Bearer | Одноразовый ticket на 30 секунд; до пяти незатраченных ticket на пользователя |
| `WS /ws?ticket=...` | Одноразовый ticket + точный Origin | Публичные счётчики событий `course.liked`, `enrollment.created/deleted`, `course.updated`; только ping/pong от клиента |

## GraphQL

Endpoint: `POST /graphql`. Публичные query `courses`, `course`; входящие защищённые: `me`, `student`, `students`, `enrollments`, вложенные записи. GraphQL DataLoader batch-ит lessons, course metrics и progress. В production introspection выключена независимо от переменной `GRAPHQL_INTROSPECTION`.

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

REST ошибки используют `application/problem+json` с `type`, `title`, `status`, `detail`, `instance`; ошибки валидации дополнительно возвращают список `{field,message}`. Основные статусы: `401`, `403`, `404`, `409`, `413`, `415`, `416`, `422`, `429`, `500`, `503`. Ответы API не содержат файловых путей. Поток видео имеет `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`; успешный Range ответ содержит `Content-Range` и `Accept-Ranges`.
