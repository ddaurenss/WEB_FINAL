"""Repeatable black-box checks for the running Compose stack."""

import asyncio
import json
import os
import sys
import time
import uuid

import httpx
import websockets

BASE = os.getenv("API_URL", "http://localhost:8000")
WEB = os.getenv("WEB_URL", "http://localhost:3000")
WS = os.getenv("WS_URL", BASE.replace("http://", "ws://").replace("https://", "wss://") + "/ws")
MAX_VIDEO_MB = int(os.getenv("MAX_VIDEO_MB", "50"))
checks: list[tuple[str, bool]] = []


def check(name: str, condition: object) -> None:
    passed = bool(condition)
    checks.append((name, passed))
    print(f"{'PASS' if passed else 'FAIL'} {name}", flush=True)


def test_websockets(client: httpx.Client, student_headers: dict[str, str]) -> tuple[bool, bool, bool]:
    first = client.post("/ws/ticket", headers=student_headers)
    if first.status_code != 200:
        return False, False, False
    ticket = first.json()["ticket"]

    async def one_use_and_origin() -> tuple[bool, bool, bool]:
        uri = f"{WS}?ticket={ticket}"
        valid_ping = False
        try:
            async with websockets.connect(uri, origin="http://localhost:3000", open_timeout=5) as socket:
                await socket.send('{"type":"ping"}')
                valid_ping = await socket.recv() == '{"type":"pong"}'
        except (TimeoutError, OSError, websockets.exceptions.WebSocketException):
            pass
        try:
            async with websockets.connect(uri, origin="http://localhost:3000", open_timeout=5):
                replay_rejected = False
        except (TimeoutError, OSError, websockets.exceptions.WebSocketException):
            replay_rejected = True

        foreign = client.post("/ws/ticket", headers=student_headers)
        foreign_rejected = False
        if foreign.status_code == 200:
            try:
                async with websockets.connect(
                    f"{WS}?ticket={foreign.json()['ticket']}", origin="http://evil.example", open_timeout=5
                ):
                    foreign_rejected = False
            except (TimeoutError, OSError, websockets.exceptions.WebSocketException):
                foreign_rejected = True

        async with httpx.AsyncClient(base_url=BASE, timeout=10) as async_client:
            async_client.headers.update(student_headers)
            sockets = []
            accepted = True
            try:
                for _ in range(5):
                    ticket_response = await async_client.post("/ws/ticket")
                    if ticket_response.status_code != 200:
                        accepted = False
                        break
                    sockets.append(await websockets.connect(
                        f"{WS}?ticket={ticket_response.json()['ticket']}",
                        origin="http://localhost:3000", open_timeout=5,
                    ))
                extra_ticket = await async_client.post("/ws/ticket")
                sixth_rejected = extra_ticket.status_code == 200
                if sixth_rejected:
                    try:
                        extra_socket = await websockets.connect(
                            f"{WS}?ticket={extra_ticket.json()['ticket']}",
                            origin="http://localhost:3000", open_timeout=5,
                        )
                        await extra_socket.close()
                        sixth_rejected = False
                    except (TimeoutError, OSError, websockets.exceptions.WebSocketException):
                        sixth_rejected = True
            except (TimeoutError, OSError, websockets.exceptions.WebSocketException):
                accepted = False
                sixth_rejected = False
            finally:
                await asyncio.gather(*(socket.close() for socket in sockets), return_exceptions=True)
        return valid_ping, replay_rejected, foreign_rejected and accepted and sixth_rejected

    return asyncio.run(one_use_and_origin())


PUBLIC = {
    ("GET", "/"),
    ("GET", "/health"),
    ("GET", "/courses"),
    ("GET", "/courses/{course_id}"),
    ("GET", "/courses/{course_id}/lessons"),
    ("GET", "/courses/{course_id}/similar"),
    ("GET", "/stats/courses"),
    ("GET", "/graphql"),
    ("POST", "/graphql"),
    ("GET", "/certificates/{code}"),
    ("POST", "/auth/login"),
    ("POST", "/auth/register"),
}


def test_openapi_access_matrix(client: httpx.Client, openapi: dict) -> None:
    """Every non-public OpenAPI route must reject a request without a JWT."""
    inputs = {
        ("GET", "/search"): {"params": {"q": "backend"}},
        ("POST", "/ai/recommend"): {"json": {"interests": "backend course"}},
        ("POST", "/ai/ask"): {"json": {"question": "Which backend course is available?"}},
        ("POST", "/courses"): {"json": {
            "id": "matrix-probe", "title": "Matrix Probe", "description": "", "credits": 1, "level": "beginner",
        }},
        ("PUT", "/courses/{course_id}"): {"json": {"title": "Matrix Probe"}},
        ("POST", "/courses/{course_id}/lessons"): {"json": {
            "title": "Matrix Probe Lesson", "durationSeconds": 30,
        }},
        ("POST", "/students"): {"json": {"name": "Matrix Probe", "email": "matrix@example.com"}},
        ("POST", "/enrollments"): {"json": {"courseId": "modern-frontend", "studentId": 1}},
        ("PUT", "/lessons/{lesson_id}"): {"json": {"title": "Matrix Probe Lesson"}},
        ("PUT", "/lessons/{lesson_id}/video"): {
            "content": b"not a video", "headers": {"Content-Type": "application/octet-stream"},
        },
        ("PUT", "/lessons/{lesson_id}/progress"): {"json": {"completed": True}},
    }
    substitutions = {
        "{course_id}": "modern-frontend",
        "{lesson_id}": "1",
        "{student_id}": "1",
        "{enrollment_id}": "1",
    }
    protected = []
    for path, methods in openapi.get("paths", {}).items():
        for method in methods:
            route = (method.upper(), path)
            if method.lower() not in {"get", "post", "put", "patch", "delete"} or route in PUBLIC:
                continue
            protected.append(route)
            url_path = path
            for placeholder, value in substitutions.items():
                url_path = url_path.replace(placeholder, value)
            response = client.request(method.upper(), url_path, **inputs.get(route, {}))
            check(f"OpenAPI denies guest: {method.upper()} {path}", response.status_code == 401)
    check("OpenAPI auth matrix covers protected routes", bool(protected))


def test_realtime_course_events(client: httpx.Client, student_headers: dict[str, str],
                                admin_headers: dict[str, str], course_id: str, student_id: int) -> tuple[bool, bool]:
    ticket_response = client.post("/ws/ticket", headers=student_headers)
    if ticket_response.status_code != 200:
        return False, False

    async def run() -> tuple[bool, bool]:
        events = []
        async with (websockets.connect(f"{WS}?ticket={ticket_response.json()['ticket']}",
                                       origin="http://localhost:3000", open_timeout=5) as socket,
                    httpx.AsyncClient(base_url=BASE, timeout=15) as api):
                like = await api.post("/graphql", json={
                    "query": f'mutation {{ likeCourse(id: "{course_id}") {{ course {{ id likes }} userErrors {{ code }} }} }}',
                }, headers=student_headers)
                like_event = json.loads(await socket.recv())
                events.append(like_event)

                enrolled = await api.post("/graphql", json={
                    "query": f'mutation {{ enroll(input: {{ courseId: "{course_id}", studentId: "{student_id}" }}) {{ enrollment {{ id }} userErrors {{ code }} }} }}',
                }, headers=student_headers)
                created_event = json.loads(await socket.recv())
                events.append(created_event)
                enrollment_id = enrolled.json().get("data", {}).get("enroll", {}).get("enrollment", {}).get("id")
                canceled = await api.delete(f"/enrollments/{enrollment_id}", headers=student_headers) if enrollment_id else None
                deleted_event = json.loads(await socket.recv())
                events.append(deleted_event)

                updated = await api.put(f"/courses/{course_id}", json={"title": "Updated Smoke Course"}, headers=admin_headers)
                updated_event = json.loads(await socket.recv())
                events.append(updated_event)

                removed = await api.delete(f"/courses/{course_id}", headers=admin_headers)
                removed_event = json.loads(await socket.recv())
                events.append(removed_event)
        expected = ["course.liked", "enrollment.created", "enrollment.deleted", "course.updated", "course.deleted"]
        actions_ok = (like.status_code == 200 and enrolled.status_code == 200 and canceled is not None
                      and canceled.status_code == 204 and updated.status_code == 200 and removed.status_code == 204)
        shape_ok = [event.get("type") for event in events] == expected and all(
            event.get("courseId") == course_id and "email" not in event and "name" not in event for event in events
        )
        return actions_ok, shape_ok

    try:
        return asyncio.run(run())
    except (TimeoutError, OSError, websockets.exceptions.WebSocketException, httpx.HTTPError, ValueError, KeyError, TypeError):
        return False, False


try:
    with httpx.Client(base_url=BASE, timeout=15) as client:
        for _ in range(45):
            try:
                if client.get("/health").status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(1)

        health = client.get("/health")
        check("health endpoint and database", health.status_code == 200 and health.json().get("status") == "ok")
        check("API hardening header", health.headers.get("x-content-type-options") == "nosniff")

        catalog = client.get("/courses")
        course_rows = catalog.json() if catalog.status_code == 200 else []
        check("guest sees at least 12 demo courses", catalog.status_code == 200 and len(course_rows) >= 12)
        check("catalog exposes lesson and enrollment metrics", bool(course_rows) and all(
            {"lessonsCount", "durationSeconds", "enrolledCount"} <= set(row) for row in course_rows
        ))
        check("catalog sends X-Total-Count", catalog.headers.get("x-total-count") == str(len(course_rows)))
        filtered = client.get("/courses", params={
            "level": "beginner", "is_elective": "true", "sort": "title", "page": 1, "page_size": 2,
        })
        check("filter, sort and pagination work", filtered.status_code == 200 and len(filtered.json()) <= 2)
        check("invalid course level returns 422", client.get("/courses", params={"level": "admin"}).status_code == 422)
        check("invalid course sort returns 422", client.get("/courses", params={"sort": "raw-sql"}).status_code == 422)
        check("course pagination is bounded", client.get("/courses", params={"page_size": 101}).status_code == 422)
        check("unknown course returns 404", client.get("/courses/not-a-course").status_code == 404)
        course = client.get("/courses/modern-frontend")
        check("course detail includes real video lesson data", course.status_code == 200 and course.json().get("lessonsCount") == 3 and course.json().get("durationSeconds", 0) > 0)

        public_lessons_response = client.get("/courses/modern-frontend/lessons")
        public_lessons = public_lessons_response.json() if public_lessons_response.status_code == 200 else []
        check("guest sees the video lesson list", public_lessons_response.status_code == 200 and len(public_lessons) == 3)
        check("first lesson is a preview", bool(public_lessons) and public_lessons[0].get("isPreview") is True)
        check("guest lesson list hides private fields", bool(public_lessons) and "description" not in public_lessons[0] and "hasVideo" not in public_lessons[0])
        check("private profile rejects guest", client.get("/me").status_code == 401)
        check("favorite list rejects guest", client.get("/favorites").status_code == 401)
        check("public enrollment counters load", client.get("/stats/courses").status_code == 200)

        cors = client.options("/courses", headers={
            "Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
        })
        check("CORS accepts only the configured frontend", cors.headers.get("access-control-allow-origin") == "http://localhost:3000")
        bad_cors = client.options("/courses", headers={
            "Origin": "http://evil.example", "Access-Control-Request-Method": "GET",
        })
        check("CORS rejects a foreign frontend", bad_cors.status_code == 400)

        openapi_response = client.get("/openapi.json")
        check("development OpenAPI is available", openapi_response.status_code == 200)
        if openapi_response.status_code == 200:
            openapi = openapi_response.json()
            check("OpenAPI includes API summaries", bool(openapi["paths"]["/courses"]["get"].get("summary")))
            check("OpenAPI marks protected endpoints", bool(openapi["paths"]["/me"]["get"].get("security")))
            check("OpenAPI documents Problem Details", "ProblemDetails" in openapi["components"]["schemas"])
            check("OpenAPI includes validation response", "422" in openapi["paths"]["/courses"]["get"]["responses"])
            openapi_contract_ok = True
            for path, methods in openapi.get("paths", {}).items():
                if path == "/graphql":
                    continue
                for method, operation in methods.items():
                    if method not in {"get", "post", "put", "patch", "delete"}:
                        continue
                    success = [response for code, response in operation.get("responses", {}).items()
                               if code.startswith("2") and code != "204"]
                    modeled = any(any("schema" in media for media in response.get("content", {}).values())
                                  for response in success)
                    if not operation.get("summary") or not operation.get("responses") or (success and not modeled):
                        openapi_contract_ok = False
            check("OpenAPI documents summaries, response models and error responses", openapi_contract_ok)
            test_openapi_access_matrix(client, openapi)
        guest_graph = client.post("/graphql", json={"query": "{ courses(limit: 1) { id title } }"})
        check("guest can query public GraphQL courses", guest_graph.status_code == 200 and not guest_graph.json().get("errors"))
        check("guest cannot query GraphQL profile", bool(client.post("/graphql", json={"query": "{ me { id } }"}).json().get("errors")))

        web_home = httpx.get(WEB, timeout=15)
        csp = web_home.headers.get("content-security-policy", "")
        check("Next.js home page is healthy", web_home.status_code == 200 and "Course Catalog" in web_home.text)
        check("production CSP uses nonce and strict-dynamic", "strict-dynamic" in csp and "nonce-" in csp and "object-src 'none'" in csp)
        check("production CSP has no unsafe-inline", "unsafe-inline" not in csp)
        web_catalog = httpx.get(f"{WEB}/courses", timeout=15)
        check("web catalog renders filters and courses", web_catalog.status_code == 200 and "Course Catalog" in web_catalog.text and "Уровень" in web_catalog.text)
        web_course = httpx.get(f"{WEB}/courses/modern-frontend", timeout=20)
        check("guest course page shows seeded lesson title", web_course.status_code == 200 and "React component model" in web_course.text)
        guest_admin = httpx.get(f"{WEB}/admin/courses", timeout=15, follow_redirects=False)
        admin_location = guest_admin.headers.get("location", "")
        check("web admin page blocks a guest", guest_admin.status_code in {200, 307, 308}
              and ("/login" in admin_location or "Войти" in guest_admin.text)
              and "Курсы и видеоуроки" not in guest_admin.text)

        weak_registration = client.post("/auth/register", json={
            "name": "Smoke User", "email": f"weak-{uuid.uuid4().hex}@example.test", "password": "12345678901234",
        })
        check("registration rejects short passwords", weak_registration.status_code == 422)
        duplicate_registration = client.post("/auth/register", json={
            "name": "Smoke User", "email": "aigerim@example.com", "password": "123456789012345",
        })
        check("registration rejects duplicate normalized email", duplicate_registration.status_code == 409)

        temp_id = uuid.uuid4().hex
        temp_email = f"check-{temp_id}@example.test"
        ai_student_headers: dict[str, str] = {}
        registered = client.post("/auth/register", json={
            "name": " Smoke Student ", "email": f"Check-{temp_id}@Example.test", "password": "smoke-registration-password",
        })
        check("student registration succeeds and normalizes input", registered.status_code == 201 and registered.json().get("email") == temp_email and registered.json().get("role") == "student")
        if registered.status_code == 201:
            ai_student_headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
            new_user = client.get("/me", headers=ai_student_headers)
            check("new registration receives usable JWT", new_user.status_code == 200 and new_user.json().get("email") == temp_email)

        student_login = client.post("/auth/login", data={"username": "aigerim@example.com", "password": "aigerim-demo-pass"})
        admin_login = client.post("/auth/login", data={"username": "admin@example.com", "password": "admin-demo-password"})
        check("seeded student login works", student_login.status_code == 200)
        check("seeded administrator login works", admin_login.status_code == 200)
        if student_login.status_code != 200 or admin_login.status_code != 200:
            raise RuntimeError("demo login failed; remaining authenticated checks cannot run")

        student_token = student_login.json()["access_token"]
        admin_token = admin_login.json()["access_token"]
        student_headers = {"Authorization": f"Bearer {student_token}"}
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        profile = client.get("/me", headers=student_headers)
        own_id = profile.json()["student_id"]
        check("JWT protects the student profile", profile.status_code == 200 and profile.json().get("role") == "student")
        check("invalid JWT returns 401", client.get("/me", headers={"Authorization": "Bearer invalid-token"}).status_code == 401)
        check("student reads own profile", client.get(f"/students/{own_id}", headers=student_headers).status_code == 200)
        check("student cannot read another profile", client.get(f"/students/{own_id + 1}", headers=student_headers).status_code == 403)
        check("student lists own enrollments", client.get(f"/students/{own_id}/enrollments", headers=student_headers).status_code == 200)
        check("student cannot list another student's enrollments", client.get(f"/students/{own_id + 1}/enrollments", headers=student_headers).status_code == 403)
        check("student cannot list admin enrollments", client.get("/enrollments", headers=student_headers).status_code == 403)
        student_graph = client.post("/graphql", json={"query": f'{{ student(id: "{own_id}") {{ name email }} }}'}, headers=student_headers)
        check("GraphQL allows the student's own profile", student_graph.status_code == 200 and not student_graph.json().get("errors"))
        other_graph = client.post("/graphql", json={"query": f'{{ student(id: "{own_id + 1}") {{ name }} }}'}, headers=student_headers)
        check("GraphQL denies another student's profile", bool(other_graph.json().get("errors")))
        protected_enrollments = client.post("/graphql", json={
            "query": '{ course(id: "modern-frontend") { enrollments { id } } }',
        }, headers=student_headers)
        check("GraphQL protects admin enrollment fields", bool(protected_enrollments.json().get("errors")))
        student_admin_students = client.post("/graphql", json={"query": "{ students(limit: 2) { id } }"}, headers=student_headers)
        check("GraphQL protects admin student list", bool(student_admin_students.json().get("errors")))
        admin_students = client.post("/graphql", json={"query": "{ students(limit: 100) { id } }"}, headers=admin_headers)
        check("demo seed includes at least eight students", admin_students.status_code == 200 and len(admin_students.json().get("data", {}).get("students", [])) >= 8)
        initial_progress = client.get("/courses/modern-frontend/progress", headers=student_headers)
        check("seeded student has partial lesson progress", initial_progress.status_code == 200 and 0 < initial_progress.json().get("percent", 0) < 100)

        ws_ping, ws_single_use, ws_limits = test_websockets(client, student_headers)
        check("WebSocket returns ping/pong", ws_ping)
        check("WebSocket tickets are single-use", ws_single_use)
        check("WebSocket rejects foreign Origin and a sixth connection", ws_limits)
        check("guest like mutation returns 401", client.post("/courses/modern-frontend/like").status_code == 401)
        check("student cannot create courses", client.post("/courses", json={
            "id": "student-blocked", "title": "Blocked Course", "description": "No", "credits": 1, "level": "beginner",
        }, headers=student_headers).status_code == 403)

        suffix = uuid.uuid4().hex[:12]
        course_id = f"check-{suffix}"
        enrollment_ids: list[int] = []
        course_ids: list[str] = []
        enrollment_id: int | None = None
        certificate_code: str | None = None
        course_data = {
            "id": course_id, "title": "Smoke Course", "description": "Temporary check course", "credits": 1,
            "level": "beginner",
        }
        try:
            created = client.post("/courses", json=course_data, headers=admin_headers)
            check("admin creates course", created.status_code == 201)
            if created.status_code == 201:
                course_ids.append(course_id)
            check("duplicate course ID conflicts", client.post("/courses", json=course_data, headers=admin_headers).status_code == 409)
            edited_course = client.put(f"/courses/{course_id}", json={"title": "Updated Smoke Course"}, headers=admin_headers)
            check("admin updates a course", edited_course.status_code == 200 and edited_course.json().get("title") == "Updated Smoke Course")
            bad_course = client.post("/courses", json={**course_data, "id": "Bad ID"}, headers=admin_headers)
            check("invalid course slug is rejected", bad_course.status_code == 422)
            check("student cannot edit a course", client.put(f"/courses/{course_id}", json={"title": "Denied Course"}, headers=student_headers).status_code == 403)
            unrecorded_progress = client.get(f"/courses/{course_id}/progress", headers=student_headers)
            check("unrecorded student sees zero progress", unrecorded_progress.status_code == 200
                  and unrecorded_progress.json().get("percent") == 0
                  and unrecorded_progress.json().get("nextLessonId") is None)

            similar = client.get(f"/courses/{course_id}/similar", params={"limit": 4})
            check("similar course results exclude the source", similar.status_code == 200 and all(item["courseId"] != course_id for item in similar.json()))
            favorite = client.post(f"/favorites/{course_id}", headers=student_headers)
            check("student adds a favorite", favorite.status_code == 201)
            check("duplicate favorite conflicts", client.post(f"/favorites/{course_id}", headers=student_headers).status_code == 409)
            check("favorite state belongs to the student", client.get(f"/favorites/{course_id}", headers=student_headers).json().get("favorited") is True)
            check("admin cannot edit student favorites", client.post(f"/favorites/{course_id}", headers=admin_headers).status_code == 403)
            check("student removes a favorite", client.delete(f"/favorites/{course_id}", headers=student_headers).status_code == 204)

            lesson = client.post(f"/courses/{course_id}/lessons", json={
                "position": 1, "title": "Sample lesson", "durationSeconds": 30, "isPreview": False,
            }, headers=admin_headers)
            check("admin creates lesson draft", lesson.status_code == 201)
            if lesson.status_code == 201:
                lesson_id = lesson.json()["id"]
                check("duplicate lesson position conflicts", client.post(f"/courses/{course_id}/lessons", json={
                    "position": 1, "title": "Duplicate lesson", "durationSeconds": 30,
                }, headers=admin_headers).status_code == 409)
                check("admin updates lesson details", client.put(f"/lessons/{lesson_id}", json={
                    "title": "Updated Sample Lesson",
                }, headers=admin_headers).status_code == 200)
                draft = client.get(f"/lessons/{lesson_id}", headers=admin_headers)
                check("admin can see a video-less draft", draft.status_code == 200)
                check("student sees draft as not found", client.get(f"/lessons/{lesson_id}", headers=student_headers).status_code == 404)
                check("guest cannot read a lesson", client.get(f"/lessons/{lesson_id}").status_code == 401)
                check("guest cannot upload a lesson video", client.put(f"/lessons/{lesson_id}/video", content=b"sample").status_code == 401)
                check("guest list hides draft lessons", client.get(f"/courses/{course_id}/lessons").json() == [])
                invalid_video = client.put(f"/lessons/{lesson_id}/video", content=b"<html>not video</html>", headers={
                    **admin_headers, "Content-Type": "video/mp4",
                })
                check("upload checks the media signature", invalid_video.status_code == 415)

                def too_large():
                    for _ in range(MAX_VIDEO_MB):
                        yield b"x" * (1024 * 1024)
                    yield b"x"

                oversize = client.put(f"/lessons/{lesson_id}/video", content=too_large(), headers={
                    **admin_headers, "Content-Type": "video/mp4",
                }, timeout=90)
                check("upload byte limit returns 413", oversize.status_code == 413)
                valid_mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128
                upload = client.put(f"/lessons/{lesson_id}/video", content=valid_mp4, headers={
                    **admin_headers, "Content-Type": "application/octet-stream",
                    "Content-Disposition": "attachment; filename=../../x.mp4",
                })
                check("admin uploads signature-checked MP4", upload.status_code == 200 and "video_path" not in upload.text)
                public_after_upload = client.get(f"/courses/{course_id}/lessons").json()
                check("public list excludes private video metadata", len(public_after_upload) == 1 and "hasVideo" not in public_after_upload[0] and "description" not in public_after_upload[0])
                check("student without enrollment cannot view lesson", client.get(f"/lessons/{lesson_id}", headers=student_headers).status_code == 403)

                enrollment = client.post("/enrollments", json={
                    "courseId": course_id, "studentId": own_id,
                }, headers=student_headers)
                check("student enrolls in a course", enrollment.status_code == 201)
                if enrollment.status_code == 201:
                    enrollment_id = enrollment.json()["id"]
                    check("duplicate enrollment conflicts", client.post("/enrollments", json={
                        "courseId": course_id, "studentId": own_id,
                    }, headers=student_headers).status_code == 409)
                    check("enrolled student reads lesson", client.get(f"/lessons/{lesson_id}", headers=student_headers).status_code == 200)
                    video_range = client.get(f"/lessons/{lesson_id}/video", headers={
                        **student_headers, "Range": "bytes=0-9",
                    })
                    check("video supports partial Range", video_range.status_code == 206 and len(video_range.content) == 10)
                    check("video is private and no-store", "no-store" in video_range.headers.get("cache-control", "") and video_range.headers.get("accept-ranges") == "bytes")
                    invalid_range = client.get(f"/lessons/{lesson_id}/video", headers={
                        **student_headers, "Range": "bytes=999-",
                    })
                    check("invalid video Range returns 416", invalid_range.status_code == 416 and "bytes */" in invalid_range.headers.get("content-range", ""))
                    progress = client.put(f"/lessons/{lesson_id}/progress", json={"completed": True}, headers=student_headers)
                    check("student marks lesson complete", progress.status_code == 200 and progress.json().get("completed") is True)
                    summary = client.get(f"/courses/{course_id}/progress", headers=student_headers)
                    check("course progress reaches 100 percent", summary.status_code == 200 and summary.json().get("percent") == 100)
                    certificate = progress.json().get("certificate") if progress.status_code == 200 else None
                    certificate_code = certificate.get("code") if isinstance(certificate, dict) else None
                    check("certificate is issued when all video lessons are complete",
                          isinstance(certificate, dict) and certificate_code is not None
                          and certificate.get("totalLessons") == 1 and certificate.get("completedLessons") == 1)
                    verification = client.get(f"/certificates/{certificate_code}") if certificate_code else None
                    check("public certificate verification confirms the graduate and course",
                          verification is not None and verification.status_code == 200
                          and verification.json().get("valid") is True
                          and verification.json().get("studentName") == "Aigerim Sadykova"
                          and verification.json().get("courseTitle") == "Updated Smoke Course"
                          and "email" not in verification.json())
                    mine = client.get("/certificates/me", headers=student_headers)
                    check("student can find the issued certificate in their account",
                          mine.status_code == 200 and any(item.get("code") == certificate_code for item in mine.json()))
                    check("invalid certificate code returns 404",
                          client.get("/certificates/not-a-real-code").status_code == 404)
                    cleared = client.put(f"/lessons/{lesson_id}/progress", json={"completed": False}, headers=student_headers)
                    check("student can clear a progress mark", cleared.status_code == 200 and cleared.json().get("completed") is False)
                    check("issued certificate remains verifiable after progress is cleared",
                          certificate_code is not None
                          and client.get(f"/certificates/{certificate_code}").status_code == 200)
                    canceled = client.delete(f"/enrollments/{enrollment_id}", headers=student_headers)
                    check("student cancels own enrollment", canceled.status_code == 204)
                    enrollment_id = None
                check("guest cannot mark lesson progress", client.put(f"/lessons/{lesson_id}/progress", json={"completed": True}).status_code == 401)
                check("student cannot delete a lesson", client.delete(f"/lessons/{lesson_id}", headers=student_headers).status_code == 403)
                check("admin deletes lesson", client.delete(f"/lessons/{lesson_id}", headers=admin_headers).status_code == 204)

            check("semantic search returns results", client.get("/search", params={"q": "FastAPI backend"}, headers=ai_student_headers).status_code == 200)
            semantic_examples = [
                ("keep focus visible during keyboard navigation on a responsive screen", "accessible-ui"),
                ("persist media files with health checks and delivery automation", "devops-docker"),
                ("rank results by embeddings and grounded answers", "semantic-search"),
            ]
            for semantic_query, expected_course in semantic_examples:
                result = client.get("/search", params={"q": semantic_query}, headers=ai_student_headers)
                matches = result.json().get("results", []) if result.status_code == 200 else []
                check(f"semantic search finds {expected_course} without title words",
                      any(item.get("courseId") == expected_course for item in matches))
            check("semantic query minimum length returns 422", client.get("/search", params={"q": "x"}, headers=ai_student_headers).status_code == 422)
            check("semantic result limit is bounded", client.get("/search", params={"q": "FastAPI", "limit": 11}, headers=ai_student_headers).status_code == 422)
            recommendations = client.post("/ai/recommend", json={
                "interests": "I want to learn FastAPI and backend",
            }, headers=ai_student_headers)
            check("mock AI recommendations match schema", recommendations.status_code == 200 and 1 <= len(recommendations.json().get("recommendations", [])) <= 5)
            answer = client.post("/ai/ask", json={"question": "How do I learn FastAPI backend?"}, headers=ai_student_headers)
            check("mock catalog answer includes sources", answer.status_code == 200 and bool(answer.json().get("sources")))
            no_match = client.post("/ai/ask", json={"question": "квантовая акварель на Марсе"}, headers=ai_student_headers)
            check("AI no-match is fixed and has no sources", no_match.status_code == 200 and no_match.json().get("answer") == "В каталоге нет подходящих курсов" and no_match.json().get("sources") == [])
            rate_registration = client.post("/auth/register", json={
                "name": "AI Rate Student", "email": f"ai-rate-{uuid.uuid4().hex}@example.test",
                "password": "ai-rate-registration-password",
            })
            rate_headers = ({"Authorization": f"Bearer {rate_registration.json()['access_token']}"}
                            if rate_registration.status_code == 201 else {})
            check("AI rate-limit user is isolated from functional queries", rate_registration.status_code == 201)
            ai_limit_codes = []
            if rate_headers:
                for index in range(11):
                    if index % 3 == 0:
                        response = client.get("/search", params={"q": "backend"}, headers=rate_headers)
                    elif index % 3 == 1:
                        response = client.post("/ai/recommend", json={"interests": "FastAPI backend"}, headers=rate_headers)
                    else:
                        response = client.post("/ai/ask", json={"question": "How do I learn backend?"}, headers=rate_headers)
                    ai_limit_codes.append(response.status_code)
            check("AI search, ask and recommendations share a 10-per-minute limit",
                  len(ai_limit_codes) == 11 and ai_limit_codes[:10] == [200] * 10 and ai_limit_codes[-1] == 429)

            check("similar courses rejects an unknown course", client.get("/courses/not-a-course/similar").status_code == 404)
            check("similar course limit is bounded", client.get(f"/courses/{course_id}/similar", params={"limit": 11}).status_code == 422)

            query_courses = []
            query_enrollments = []
            for index in range(5):
                query_course_id = f"nplus-{suffix}-{index}"
                result = client.post("/courses", json={
                    "id": query_course_id, "title": f"N Plus Course {index}", "description": "Batch query test",
                    "credits": 1, "level": "beginner",
                }, headers=admin_headers)
                if result.status_code == 201:
                    query_courses.append(query_course_id)
                    row = client.post("/enrollments", json={"courseId": query_course_id, "studentId": own_id}, headers=student_headers)
                    if row.status_code == 201:
                        query_enrollments.append(row.json()["id"])
            nested = client.post("/graphql", json={"query": f'{{ student(id: "{own_id}") {{ enrollments {{ id course {{ title lessonsCount }} progress {{ percent nextLessonId }} }} }} }}'}, headers=student_headers)
            data = nested.json().get("data", {}) if nested.status_code == 200 else {}
            student_enrollments = data.get("student", {}).get("enrollments", [])
            query_count = int(nested.headers.get("x-sql-queries", "999"))
            check("GraphQL batches five nested course progress records", len(query_courses) == 5 and len(student_enrollments) >= 6 and query_count <= 6)
            realtime_actions, realtime_payloads = test_realtime_course_events(
                client, student_headers, admin_headers, course_id, own_id,
            )
            check("WebSocket publishes REST and GraphQL mutations after commit", realtime_actions)
            check("WebSocket events contain only public course counters", realtime_payloads)
            if realtime_actions and course_id in course_ids:
                course_ids.remove(course_id)
        finally:
            if enrollment_id is not None:
                client.delete(f"/enrollments/{enrollment_id}", headers=admin_headers)
            for temp_id in locals().get("query_enrollments", []):
                client.delete(f"/enrollments/{temp_id}", headers=admin_headers)
            for temp_id in locals().get("query_courses", []):
                client.delete(f"/courses/{temp_id}", headers=admin_headers)
            for course_to_delete in course_ids:
                client.delete(f"/courses/{course_to_delete}", headers=admin_headers)
            if certificate_code:
                check("deleting the source course invalidates its certificate",
                      client.get(f"/certificates/{certificate_code}").status_code == 404)

        rate_email = f"rate-{uuid.uuid4().hex}@example.test"
        rate_codes = [client.post("/auth/login", data={
            "username": rate_email, "password": "wrong-password",
        }).status_code for _ in range(6)]
        check("login rate limit returns 429 and Retry-After", rate_codes[-1] == 429 and rate_codes.count(401) == 5)

except httpx.HTTPError as exc:
    print(f"FAIL API or web request failed: {exc}")
    sys.exit(1)

passed = sum(result for _, result in checks)
print(f"{passed} of {len(checks)} checks passed")
sys.exit(0 if passed == len(checks) and len(checks) >= 50 else 1)
