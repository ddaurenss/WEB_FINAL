"""Course Catalog API backed by PostgreSQL (Lab 7)."""
from typing import Annotated, Literal
from pathlib import Path
import os, mimetypes
import asyncio
import time, re
import json
from fastapi import Depends, FastAPI, Query, HTTPException, Response, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from db import get_db
from models import Course, Enrollment, Student, Lesson, LessonProgress, CourseEmbedding, Favorite
from schemas import CourseOut, CourseStats, EnrollmentDetail, EnrollmentIn, EnrollmentOut, StudentIn, StudentOut
import problem
import services
import counter
from graphql_api import graphql_app
from auth import CurrentUser, can_access_student, get_optional_user, require_admin, router as auth_router
from schemas import UserOut
from realtime import hub
from fastapi import WebSocket, WebSocketDisconnect
from config import settings
from pydantic import BaseModel, Field
from embeddings import MODEL as EMBEDDING_MODEL, content as course_content, content_hash, embed, similarity
from threading import Lock

app = FastAPI(title="Course Catalog API", docs_url=None if settings.env == "production" else "/docs",
              redoc_url=None if settings.env == "production" else "/redoc",
              openapi_url=None if settings.env == "production" else "/openapi.json")
problem.install(app)
counter.install(app)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                   allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def secure_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = response.headers.get("Cache-Control", "no-store")
    return response
SessionDep = Annotated[Session, Depends(get_db)]
app.include_router(graphql_app, prefix="/graphql")
app.include_router(auth_router)

@app.on_event("startup")
async def capture_event_loop():
    hub.loop = asyncio.get_running_loop()

@app.post("/ws/ticket")
def create_ws_ticket(user: CurrentUser):
    return {"ticket": hub.issue(user.id)}

@app.websocket("/ws")
async def websocket_events(websocket: WebSocket, ticket: str):
    if websocket.headers.get("origin") != settings.frontend_origin:
        await websocket.close(code=4403); return
    user_id = hub.consume(ticket)
    if user_id is None:
        await websocket.close(code=4401); return
    active = hub.clients.get(user_id, set())
    if len(active) >= 5:
        await websocket.close(code=4429); return
    await websocket.accept()
    hub.clients.setdefault(user_id, set()).add(websocket)
    try:
        while True:
            message = await websocket.receive_text()
            if len(message.encode("utf-8")) > 1024 or message != '{"type":"ping"}':
                await websocket.close(code=1008); break
            await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(user_id, websocket)

VIDEO_DIR = Path(os.getenv("VIDEO_DIR", "/tmp/course-videos"))
MAX_VIDEO_MB = int(os.getenv("MAX_VIDEO_MB", "50"))
VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
_ai_limits: dict[int, list[float]] = {}
_ai_limit_lock = Lock()

class InterestInput(BaseModel):
    interests: str = Field(min_length=3, max_length=500)
class QuestionInput(BaseModel):
    question: str = Field(min_length=3, max_length=500)
class SearchInput(BaseModel):
    q: str = Field(min_length=2, max_length=500)
class CourseInput(BaseModel):
    id: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(max_length=5000)
    credits: int = Field(gt=0, le=100)
    level: Literal["beginner", "intermediate", "advanced"]
    isElective: bool = False
class LessonInput(BaseModel):
    position: int = Field(gt=0)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=5000)
    durationSeconds: int = Field(default=0, ge=0, le=86400)
    isPreview: bool = False

def _ai_allowed(user):
    now = time.monotonic()
    with _ai_limit_lock:
        recent = [stamp for stamp in _ai_limits.get(user.id, []) if now - stamp < 60]
        if len(recent) >= 10: raise HTTPException(429, "rate-limited", headers={"Retry-After": "60"})
        recent.append(now); _ai_limits[user.id] = recent

def _embed_text(text: str):
    if settings.ai_mode == "mock":
        return embed(text, settings.embedding_dimensions)
    if not settings.openai_api_key:
        raise HTTPException(503, "ai-unavailable: OPENAI_API_KEY is not configured")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=1)
        result = client.embeddings.create(model=settings.openai_embedding_model, input=text, dimensions=settings.embedding_dimensions)
        return result.data[0].embedding
    except HTTPException: raise
    except Exception as exc: raise HTTPException(503, "ai-unavailable: AI service temporarily unavailable") from exc

def _complete(system: str, user_content: str) -> str:
    if settings.ai_mode == "mock": return ""
    if not settings.openai_api_key:
        raise HTTPException(503, "ai-unavailable: OPENAI_API_KEY is not configured")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=1)
        result = client.chat.completions.create(model=settings.openai_model, messages=[
            {"role": "system", "content": system}, {"role": "user", "content": user_content}], max_completion_tokens=600)
        return result.choices[0].message.content or ""
    except Exception as exc: raise HTTPException(503, "ai-unavailable: AI service temporarily unavailable") from exc

def _course_vectors(db: Session):
    courses = db.scalars(select(Course)).all()
    model_name = settings.openai_embedding_model if settings.ai_mode == "live" else EMBEDDING_MODEL
    result = []
    for course in courses:
        digest = content_hash(course)
        row = db.get(CourseEmbedding, course.id)
        if row is None or row.content_hash != digest or row.model != model_name:
            vector = _embed_text(course_content(course))
            if row is None:
                row = CourseEmbedding(course_id=course.id, model=model_name, content_hash=digest, embedding=vector); db.add(row)
            else: row.model, row.content_hash, row.embedding = model_name, digest, vector
        result.append((course, row.embedding))
    db.commit()
    return result

def _rank_courses(db: Session, query: str, limit: int = 4):
    vector = _embed_text(query)
    return sorted(((course, similarity(vector, embedding)) for course, embedding in _course_vectors(db)), key=lambda item: (-item[1], item[0].id))[:limit]

def lesson_access(db: Session, lesson: Lesson, user, preview=True):
    if user.role == "admin": return
    if preview and lesson.is_preview: return
    if user.student_id is None or db.scalar(select(Enrollment.id).where(
        Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id)) is None:
        raise HTTPException(403, "Course enrollment required")

@app.get("/health")
def health(db: SessionDep):
    db.execute(select(1))
    return {"status": "ok"}

@app.post("/ai/recommend")
def recommend_courses(data: InterestInput, db: SessionDep, user: CurrentUser):
    _ai_allowed(user)
    excluded = set(db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == user.student_id)).all()) if user.student_id else set()
    ranked = [(course, score) for course, score in _rank_courses(db, data.interests, 12) if course.id not in excluded][:5]
    if not ranked:
        ranked = [(course, 0.0) for course in db.scalars(select(Course).order_by(Course.likes.desc()).limit(5)).all() if course.id not in excluded]
    recommendations = [{"courseId": course.id, "reason": f"{course.title} matches your interests in {data.interests[:80]}"[:300]} for course, _ in ranked]
    if settings.ai_mode == "live" and ranked:
        from pathlib import Path
        system = Path(__file__).parent.joinpath("prompts/advisor.md").read_text(encoding="utf-8") + " Return JSON only with a recommendations array of {courseId,reason}."
        catalog = [{"id": c.id, "title": c.title, "description": c.description, "credits": c.credits, "level": c.level} for c, _ in ranked]
        last_error = "invalid recommendation response"
        for _ in range(2):
            try:
                answer = json.loads(_complete(system, json.dumps({"interests": data.interests, "courses": catalog}, ensure_ascii=False)))
                items = answer["recommendations"]
                if not 1 <= len(items) <= 5: raise ValueError
                known = {c.id for c, _ in ranked}; seen = set()
                clean = []
                for item in items:
                    cid, reason = item["courseId"], item["reason"]
                    if cid not in known or cid in seen or not isinstance(reason, str) or len(reason) > 300: raise ValueError
                    seen.add(cid); clean.append({"courseId": cid, "reason": reason})
                recommendations = clean; break
            except Exception:
                last_error = "invalid recommendation response"
        else: raise HTTPException(502, "ai-bad-response: " + last_error)
    return {"mode": settings.ai_mode, "model": settings.openai_model if settings.ai_mode == "live" else EMBEDDING_MODEL, "recommendations": recommendations}

@app.get("/search")
def semantic_search(db: SessionDep, user: CurrentUser, q: str = Query(min_length=2, max_length=500), limit: int = Query(default=10, ge=1, le=20)):
    _ai_allowed(user)
    ranked = [(course, score) for course, score in _rank_courses(db, q, 100) if score >= settings.search_min_score][:limit]
    return {"mode": settings.ai_mode, "model": settings.openai_embedding_model if settings.ai_mode == "live" else EMBEDDING_MODEL, "results": [{"courseId": c.id, "title": c.title, "score": round(score, 4)} for c, score in ranked]}

@app.post("/ai/ask")
def ask_catalog(data: QuestionInput, db: SessionDep, user: CurrentUser):
    _ai_allowed(user)
    ranked = [(course, score) for course, score in _rank_courses(db, data.question, 4) if score >= settings.search_min_score]
    if not ranked: return {"mode": settings.ai_mode, "model": settings.openai_model if settings.ai_mode == "live" else EMBEDDING_MODEL, "answer": "В каталоге нет подходящих курсов", "sources": []}
    names = ", ".join(course.title for course, _ in ranked)
    answer = f"По вашему вопросу подходят курсы: {names}."
    if settings.ai_mode == "live":
        from pathlib import Path
        system = Path(__file__).parent.joinpath("prompts/advisor.md").read_text(encoding="utf-8") + " Answer only using the supplied catalog context. Do not invent course IDs."
        context = [{"id": c.id, "title": c.title, "description": c.description, "credits": c.credits, "level": c.level} for c, _ in ranked]
        answer = _complete(system, json.dumps({"question": data.question, "courses": context}, ensure_ascii=False))[:2000]
    return {"mode": settings.ai_mode, "model": settings.openai_model if settings.ai_mode == "live" else EMBEDDING_MODEL, "answer": answer,
            "sources": [{"courseId": course.id, "title": course.title, "score": round(score, 4)} for course, score in ranked]}

@app.get("/courses/{course_id}/similar")
def similar_courses(course_id: str, db: SessionDep, limit: int = Query(default=4, ge=1, le=10)):
    course = db.get(Course, course_id)
    if course is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    vector = _embed_text(course_content(course))
    ranked = [(item, score) for item, vec in _course_vectors(db) if item.id != course_id for score in [similarity(vector, vec)]]
    ranked.sort(key=lambda item: (-item[1], item[0].id))
    return [{"courseId": item.id, "title": item.title, "score": round(score, 4)} for item, score in ranked[:limit]]

@app.get("/courses/{course_id}/lessons")
def list_lessons(course_id: str, db: SessionDep, user: Annotated[object | None, Depends(get_optional_user)]):
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    stmt = select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.position)
    rows = db.scalars(stmt).all()
    if user and user.role == "admin":
        return [{"id": x.id, "position": x.position, "title": x.title, "description": x.description,
                 "durationSeconds": x.duration_seconds, "isPreview": x.is_preview, "hasVideo": bool(x.video_path),
                 "videoType": x.video_type, "videoSize": x.video_size} for x in rows]
    return [{"id": x.id, "position": x.position, "title": x.title, "durationSeconds": x.duration_seconds,
             "isPreview": x.is_preview} for x in rows if x.video_path]

@app.post("/courses/{course_id}/lessons", status_code=201)
def create_lesson(course_id: str, data: LessonInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    row = Lesson(course_id=course_id, position=data.position, title=data.title, description=data.description, duration_seconds=data.durationSeconds, is_preview=data.isPreview)
    db.add(row); db.commit(); db.refresh(row)
    return {"id": row.id, "courseId": row.course_id, "position": row.position, "title": row.title}

@app.put("/lessons/{lesson_id}/video")
async def upload_video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = VIDEO_DIR / f".lesson-{lesson_id}-{os.urandom(8).hex()}.uploading"
    size = 0
    first_bytes = bytearray()
    try:
        with temp_path.open("wb") as stream:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_VIDEO_MB * 1024 * 1024:
                    raise services.ServiceError("VIDEO_TOO_LARGE", "Video exceeds the upload limit")
                if len(first_bytes) < 16: first_bytes.extend(chunk[:16-len(first_bytes)])
                stream.write(chunk)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    signature = bytes(first_bytes)
    # Detect the container from bytes instead of trusting the client MIME header.
    if len(signature) >= 12 and signature[4:8] == b"ftyp":
        content_type = "video/mp4"
    elif signature.startswith(b"\x1aE\xdf\xa3"):
        content_type = "video/webm"
    else:
        temp_path.unlink(missing_ok=True)
        raise services.ServiceError("UNSUPPORTED_VIDEO_TYPE", "Only MP4 and WebM videos are supported")
    extension = "mp4" if content_type == "video/mp4" else "webm"
    path = VIDEO_DIR / f"lesson-{os.urandom(16).hex()}.{extension}"
    old_path = Path(lesson.video_path) if lesson.video_path else None
    try:
        temp_path.replace(path)
        lesson.video_path, lesson.video_type, lesson.video_size = str(path), content_type, size
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        db.rollback()
        raise
    if old_path and old_path != path: old_path.unlink(missing_ok=True)
    return {"id": lesson_id, "hasVideo": True, "videoSize": size}

@app.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if not lesson.video_path and user.role != "admin":
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    lesson_access(db, lesson, user)
    return {"id": lesson.id, "courseId": lesson.course_id, "position": lesson.position, "title": lesson.title,
            "description": lesson.description, "durationSeconds": lesson.duration_seconds, "isPreview": lesson.is_preview}

@app.put("/lessons/{lesson_id}")
def update_lesson(lesson_id: int, data: dict, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    for key, attr in (("position", "position"), ("title", "title"), ("description", "description"),
                      ("durationSeconds", "duration_seconds"), ("isPreview", "is_preview")):
        if key in data: setattr(lesson, attr, data[key])
    db.commit()
    return {"id": lesson.id, "courseId": lesson.course_id, "position": lesson.position, "title": lesson.title}

@app.delete("/lessons/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    path = Path(lesson.video_path) if lesson.video_path else None
    db.delete(lesson); db.commit()
    if path: path.unlink(missing_ok=True)

@app.get("/lessons/{lesson_id}/video")
def read_video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not lesson.video_path:
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")
    lesson_access(db, lesson, user)
    path = Path(lesson.video_path)
    if not path.is_file():
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")
    size = path.stat().st_size
    start, end, status = 0, size - 1, 200
    range_header = request.headers.get("range")
    if range_header:
        try:
            unit, value = range_header.split("=", 1)
            left, right = value.split("-", 1)
            if unit != "bytes": raise ValueError
            if left:
                start = int(left); end = int(right) if right else size - 1
            else:
                count = int(right); start = max(0, size - count)
            if start < 0 or end >= size or start > end: raise ValueError
            status = 206
        except ValueError:
            raise HTTPException(416, "Invalid byte range", headers={"Content-Range": f"bytes */{size}"})
    length = end - start + 1
    def chunks():
        with path.open("rb") as stream:
            stream.seek(start)
            remaining = length
            while remaining:
                chunk = stream.read(min(64 * 1024, remaining))
                if not chunk: break
                remaining -= len(chunk)
                yield chunk
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(length), "X-Content-Type-Options": "nosniff", "Cache-Control": "private"}
    if status == 206: headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(chunks(), status_code=status, media_type=lesson.video_type or "application/octet-stream", headers=headers)

@app.put("/lessons/{lesson_id}/progress")
def set_progress(lesson_id: int, data: dict, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or not lesson.video_path: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student enrollment required")
    if db.scalar(select(Enrollment.id).where(Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id)) is None:
        raise HTTPException(403, "Student enrollment required")
    item = db.scalar(select(LessonProgress).where(LessonProgress.lesson_id == lesson_id, LessonProgress.student_id == user.student_id))
    if item is None:
        item = LessonProgress(lesson_id=lesson_id, student_id=user.student_id, completed=bool(data.get("completed", False)))
        db.add(item)
    else: item.completed = bool(data.get("completed", False))
    db.commit()
    return {"lessonId": lesson_id, "completed": item.completed}

@app.get("/courses/{course_id}/progress")
def course_progress(course_id: str, db: SessionDep, user: CurrentUser):
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if user.role != "student" or user.student_id is None or db.scalar(select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.student_id == user.student_id)) is None:
        raise HTTPException(403, "Course enrollment required")
    total = db.scalar(select(func.count(Lesson.id)).where(Lesson.course_id == course_id, Lesson.video_path.is_not(None))) or 0
    done = db.scalar(select(func.count(LessonProgress.id)).join(Lesson).where(Lesson.course_id == course_id, LessonProgress.student_id == user.student_id, LessonProgress.completed.is_(True))) if user.student_id else 0
    ids = db.scalars(select(LessonProgress.lesson_id).join(Lesson).where(Lesson.course_id == course_id, LessonProgress.student_id == user.student_id, LessonProgress.completed.is_(True), Lesson.video_path.is_not(None))).all()
    lesson_ids = db.scalars(select(Lesson.id).where(Lesson.course_id == course_id, Lesson.video_path.is_not(None)).order_by(Lesson.position)).all()
    next_id = next((lid for lid in lesson_ids if lid not in set(ids)), None)
    return {"courseId": course_id, "completedLessonIds": ids, "completedLessons": done or 0, "totalLessons": total,
            "percent": round(100 * (done or 0) / total) if total else 0, "nextLessonId": next_id}

@app.get("/")
def read_root():
    return {"message": "Course Catalog API is running"}

@app.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user

def pagination(page: Annotated[int, Query(ge=1)] = 1,
               page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    return {"offset": (page - 1) * page_size, "limit": page_size}

@app.get("/courses", response_model=list[CourseOut])
def list_courses(db: SessionDep, p: Annotated[dict, Depends(pagination)],
                 is_elective: bool | None = None,
                 sort: Literal["popular", "title"] = "popular",
                 level: Literal["beginner", "intermediate", "advanced"] | None = None):
    stmt = select(Course)
    if is_elective is not None:
        stmt = stmt.where(Course.is_elective == is_elective)
    if level is not None:
        stmt = stmt.where(Course.level == level)
    order = (Course.title, Course.id) if sort == "title" else (Course.likes.desc(), Course.id)
    return db.scalars(stmt.order_by(*order).offset(p["offset"]).limit(p["limit"])).all()

@app.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: str, db: SessionDep):
    course = db.get(Course, course_id)
    if course is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    return course

@app.post("/courses/{course_id}/like", response_model=CourseOut)
def like_course(course_id: str, db: SessionDep, user: CurrentUser):
    course = services.like_course(db, course_id)
    hub.emit({"type": "course.liked", "courseId": course.id, "likes": course.likes})
    return course

@app.post("/courses", status_code=201, response_model=CourseOut)
def create_course(data: CourseInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    if db.get(Course, data.id): raise services.ServiceError("COURSE_ID_TAKEN", "Course ID already exists")
    row = Course(id=data.id, title=data.title, description=data.description, credits=data.credits,
                 is_elective=data.isElective, level=data.level)
    db.add(row); db.commit(); db.refresh(row); return row

@app.put("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: str, data: dict, db: SessionDep, user: CurrentUser):
    require_admin(user)
    row = db.get(Course, course_id)
    if row is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    for key, attr in (("title", "title"), ("description", "description"), ("credits", "credits"),
                      ("isElective", "is_elective"), ("level", "level")):
        if key in data: setattr(row, attr, data[key])
    db.commit(); db.refresh(row)
    hub.emit({"type": "course.updated", "courseId": row.id})
    return row

@app.delete("/courses/{course_id}", status_code=204)
def delete_course(course_id: str, db: SessionDep, user: CurrentUser):
    require_admin(user)
    row = db.get(Course, course_id)
    if row is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if db.scalar(select(Enrollment.id).where(Enrollment.course_id == course_id)):
        raise services.ServiceError("COURSE_HAS_ENROLLMENTS", "Course still has enrollments")
    paths = db.scalars(select(Lesson.video_path).where(Lesson.course_id == course_id, Lesson.video_path.is_not(None))).all()
    db.delete(row); db.commit()
    for file_path in paths: Path(file_path).unlink(missing_ok=True)
    hub.emit({"type": "course.deleted", "courseId": course_id})

@app.post("/students", response_model=StudentOut, status_code=201)
def create_student(data: StudentIn, db: SessionDep, user: CurrentUser):
    require_admin(user)
    return services.create_student(db, data.name, data.email)

@app.post("/enrollments", response_model=EnrollmentOut, status_code=201)
def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, data.student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot enroll another student")
    row = services.enroll(db, data.course_id, data.student_id)
    enrolled = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == row.course_id)) or 0
    hub.emit({"type": "enrollment.created", "courseId": row.course_id, "enrolled": enrolled})
    return row

@app.delete("/enrollments/{enrollment_id}", status_code=204)
def delete_enrollment(enrollment_id: int, db: SessionDep, user: CurrentUser):
    row = db.get(Enrollment, enrollment_id)
    if row is None: raise services.ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    if not can_access_student(user, row.student_id): raise HTTPException(403, "Cannot cancel another student's enrollment")
    course_id = row.course_id
    db.delete(row); db.commit()
    enrolled = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)) or 0
    hub.emit({"type": "enrollment.deleted", "courseId": course_id, "enrolled": enrolled})

def enrollment_details():
    return (
        select(
            Enrollment.id,
            Enrollment.course_id,
            Course.title.label("course_title"),
            Enrollment.student_id,
            Student.name.label("student_name"),
            Enrollment.enrolled_at,
        )
        .join(Enrollment.course)
        .join(Enrollment.student)
        .order_by(Enrollment.id)
    )


@app.get("/enrollments", response_model=list[EnrollmentDetail])
def list_enrollments(db: SessionDep, user: CurrentUser):
    require_admin(user)
    return db.execute(enrollment_details()).all()


@app.get("/students/{student_id}", response_model=StudentOut)
def get_student(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot access another student")
    student = db.get(Student, student_id)
    if student is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    return student


@app.get("/students/{student_id}/enrollments", response_model=list[EnrollmentDetail])
def list_student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot access another student's enrollments")
    stmt = enrollment_details().where(Enrollment.student_id == student_id)
    return db.execute(stmt).all()

@app.get("/stats/courses", response_model=list[CourseStats])
def course_stats(db: SessionDep):
    enrolled = func.count(Enrollment.id).label("enrolled")
    stmt = select(Course.id.label("course_id"), enrolled).outerjoin(Course.enrollments)
    return db.execute(stmt.group_by(Course.id).order_by(enrolled.desc(), Course.id)).all()

@app.get("/favorites")
def get_favorites(db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    stmt = select(Course.id, Course.title, Course.description, Course.credits, Course.is_elective, Course.likes, Course.level, Favorite.created_at).join(Favorite, Favorite.course_id == Course.id).where(Favorite.student_id == user.student_id).order_by(Favorite.created_at.desc())
    rows = db.execute(stmt).mappings().all()
    return [{"id": row["id"], "title": row["title"], "description": row["description"], "credits": row["credits"],
             "isElective": row["is_elective"], "likes": row["likes"], "level": row["level"], "createdAt": row["created_at"]} for row in rows]

@app.get("/favorites/{course_id}")
def favorite_state(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    return {"courseId": course_id, "favorited": bool(db.scalar(select(Favorite.id).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id)))}

@app.post("/favorites/{course_id}", status_code=201)
def add_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if db.scalar(select(Favorite.id).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id)):
        raise services.ServiceError("ALREADY_FAVORITED", "Course is already in favorites")
    row = Favorite(student_id=user.student_id, course_id=course_id)
    db.add(row); db.commit()
    return {"courseId": course_id, "favorited": True}

@app.delete("/favorites/{course_id}", status_code=204)
def remove_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    row = db.scalar(select(Favorite).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id))
    if row is None: raise HTTPException(404, "favorite-not-found")
    db.delete(row); db.commit()
