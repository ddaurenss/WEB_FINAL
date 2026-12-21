"""Course Catalog API backed by PostgreSQL (Lab 7)."""
import asyncio
import json
import logging
import os
import re
import secrets
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

import counter
import problem
import services
from auth import CurrentUser, can_access_student, get_optional_user, require_admin
from auth import router as auth_router
from config import settings
from db import SessionLocal, get_db
from embeddings import MODEL as EMBEDDING_MODEL
from embeddings import content as course_content
from embeddings import content_hash, embed, similarity
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from feature_routes import router as features_router
from graphql_api import graphql_app
from models import (
    Certificate,
    Course,
    CourseEmbedding,
    CourseLike,
    Enrollment,
    Favorite,
    Lesson,
    LessonProgress,
    Review,
    Student,
    Tag,
)
from pydantic import BaseModel, ConfigDict, Field, model_validator
from realtime import hub
from schemas import (
    AskOut,
    CertificateOut,
    CertificateVerificationOut,
    CourseLikeStateOut,
    CourseOut,
    CourseProgressOut,
    CourseStats,
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    FavoriteCourseOut,
    FavoriteStateOut,
    HealthOut,
    LessonMutationOut,
    LessonOut,
    ProblemDetails,
    ProgressToggleOut,
    RecommendationOut,
    RootOut,
    SearchResultOut,
    SemanticSearchOut,
    StudentIn,
    StudentOut,
    TicketOut,
    UserOut,
    VideoUploadOut,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload
from video_processing import process_video_file

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("course_catalog.ai")

PROBLEM_RESPONSES = {status: {"model": ProblemDetails, "description": title} for status, title in {
    401: "Authentication required", 403: "Access denied", 404: "Resource not found", 409: "Conflict",
    413: "Upload is too large", 415: "Unsupported media type", 416: "Invalid byte range",
    422: "Request validation failed", 429: "Rate limit exceeded", 500: "Unexpected server error",
    502: "AI provider returned an invalid response",
    503: "Service temporarily unavailable",
}.items()}
app = FastAPI(title="Course Catalog API", responses=PROBLEM_RESPONSES, docs_url=None if settings.env == "production" else "/docs",
              redoc_url=None if settings.env == "production" else "/redoc",
              openapi_url=None if settings.env == "production" else "/openapi.json")
problem.install(app)
counter.install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Range", "Accept"],
    expose_headers=["X-Total-Count", "Accept-Ranges", "Content-Range", "Content-Length"],
)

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
app.include_router(features_router)

@app.on_event("startup")
async def capture_event_loop():
    hub.loop = asyncio.get_running_loop()
    pending = []
    with SessionLocal() as db:
        pending = db.execute(select(Lesson.id, Lesson.video_key).where(
            Lesson.video_key.is_not(None), Lesson.video_status.in_(["draft", "processing"]),
        )).all()
    for lesson_id, video_key in pending:
        await asyncio.to_thread(process_video_file, lesson_id, video_key)

@app.post("/ws/ticket", response_model=TicketOut, summary="Issue a one-use WebSocket ticket", responses=PROBLEM_RESPONSES)
def create_ws_ticket(user: CurrentUser):
    try:
        return {"ticket": hub.issue(user.id)}
    except ValueError:
        raise HTTPException(429, "Too many outstanding WebSocket tickets", headers={"Retry-After": "30"}) from None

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
_ai_last_prune = 0.0

class InterestInput(BaseModel):
    interests: str = Field(min_length=3, max_length=500)
class QuestionInput(BaseModel):
    question: str = Field(min_length=3, max_length=500)
class SearchInput(BaseModel):
    q: str = Field(min_length=2, max_length=500)
class CourseInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=64)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    credits: int = Field(gt=0, le=100)
    level: Literal["beginner", "intermediate", "advanced"]
    isElective: bool = False

class CourseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    credits: int | None = Field(default=None, gt=0, le=100)
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    isElective: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one course field is required")
        return self

class LessonInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    position: int | None = Field(default=None, gt=0)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    durationSeconds: int = Field(default=1, ge=1, le=21600)
    isPreview: bool = False

class LessonUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    position: int | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    durationSeconds: int | None = Field(default=None, ge=1, le=21600)
    isPreview: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one lesson field is required")
        return self

class ProgressInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    completed: bool

def _ai_allowed(user):
    global _ai_last_prune
    now = time.monotonic()
    with _ai_limit_lock:
        if now - _ai_last_prune >= 60:
            for old_user, old_stamps in list(_ai_limits.items()):
                fresh = [stamp for stamp in old_stamps if now - stamp < 60]
                if fresh:
                    _ai_limits[old_user] = fresh
                else:
                    _ai_limits.pop(old_user, None)
            _ai_last_prune = now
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
        started = time.monotonic()
        client = OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=1)
        result = client.embeddings.create(model=settings.openai_embedding_model, input=text, dimensions=settings.embedding_dimensions)
        usage = getattr(result, "usage", None)
        logger.info("ai_call kind=embedding model=%s duration_ms=%d tokens=%s",
                    settings.openai_embedding_model, int((time.monotonic() - started) * 1000),
                    getattr(usage, "total_tokens", "unknown"))
        return result.data[0].embedding
    except HTTPException: raise
    except Exception as exc: raise HTTPException(503, "ai-unavailable: AI service temporarily unavailable") from exc

def _complete(system: str, user_content: str) -> str:
    if settings.ai_mode == "mock": return ""
    if not settings.openai_api_key:
        raise HTTPException(503, "ai-unavailable: OPENAI_API_KEY is not configured")
    try:
        from openai import OpenAI
        started = time.monotonic()
        client = OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=1)
        result = client.chat.completions.create(model=settings.openai_model, messages=[
            {"role": "system", "content": system}, {"role": "user", "content": user_content}], max_completion_tokens=600)
        usage = getattr(result, "usage", None)
        logger.info("ai_call kind=chat model=%s duration_ms=%d prompt_tokens=%s completion_tokens=%s",
                    settings.openai_model, int((time.monotonic() - started) * 1000),
                    getattr(usage, "prompt_tokens", "unknown"), getattr(usage, "completion_tokens", "unknown"))
        return result.choices[0].message.content or ""
    except Exception as exc: raise HTTPException(503, "ai-unavailable: AI service temporarily unavailable") from exc

def _course_vectors(db: Session):
    courses = db.scalars(select(Course).options(selectinload(Course.tags))).all()
    model_name = _embedding_model_name()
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

def _embedding_model_name() -> str:
    model = settings.openai_embedding_model if settings.ai_mode == "live" else EMBEDDING_MODEL
    return f"{model}-{settings.embedding_dimensions}"

def refresh_course_embedding(db: Session, course_id: str) -> bool:
    """Refresh an index after a course commit without rolling back the course change."""
    course = db.get(Course, course_id)
    if course is None:
        return False
    try:
        vector = _embed_text(course_content(course))
        model_name = _embedding_model_name()
        row = db.get(CourseEmbedding, course_id)
        if row is None:
            db.add(CourseEmbedding(course_id=course_id, model=model_name,
                                   content_hash=content_hash(course), embedding=vector))
        else:
            row.model = model_name
            row.content_hash = content_hash(course)
            row.embedding = vector
        db.commit()
        return True
    except (HTTPException, SQLAlchemyError, TypeError, ValueError):
        db.rollback()
        logger.warning("course_embedding_refresh_failed course_id=%s", course_id)
        return False

def _rank_courses(db: Session, query: str, limit: int = 4):
    vector = _embed_text(query)
    return sorted(((course, similarity(vector, embedding)) for course, embedding in _course_vectors(db)), key=lambda item: (-item[1], item[0].id))[:limit]

def lesson_access(db: Session, lesson: Lesson, user, preview=True):
    if user.role == "admin": return
    if preview and lesson.is_preview: return
    if user.student_id is None or db.scalar(select(Enrollment.id).where(
        Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id)) is None:
        raise HTTPException(403, "Course enrollment required")

@app.get("/health", response_model=HealthOut, summary="Check API and database health", responses={503: PROBLEM_RESPONSES[503]})
def health(db: SessionDep):
    db.execute(select(1))
    return {"status": "ok"}

@app.post("/ai/recommend", response_model=RecommendationOut, summary="Recommend courses from student interests", responses=PROBLEM_RESPONSES)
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
            except HTTPException:
                raise
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                last_error = "invalid recommendation response"
        else: raise HTTPException(502, "ai-bad-response: " + last_error)
    return {"mode": settings.ai_mode, "model": settings.openai_model if settings.ai_mode == "live" else _embedding_model_name(), "recommendations": recommendations}

@app.get("/search", response_model=SemanticSearchOut, summary="Search courses by semantic meaning", responses=PROBLEM_RESPONSES)
def semantic_search(db: SessionDep, user: CurrentUser, q: str = Query(min_length=2, max_length=200), limit: int = Query(default=5, ge=1, le=10)):
    _ai_allowed(user)
    ranked = [(course, score) for course, score in _rank_courses(db, q, 100) if score >= settings.search_min_score][:limit]
    return {"mode": settings.ai_mode, "model": _embedding_model_name(), "results": [{"courseId": c.id, "title": c.title, "score": round(score, 4)} for c, score in ranked]}

@app.post("/ai/ask", response_model=AskOut, summary="Answer a question using retrieved catalog courses", responses=PROBLEM_RESPONSES)
def ask_catalog(data: QuestionInput, db: SessionDep, user: CurrentUser):
    _ai_allowed(user)
    ranked = [(course, score) for course, score in _rank_courses(db, data.question, 4) if score >= settings.search_min_score]
    if not ranked: return {"mode": settings.ai_mode, "model": _embedding_model_name(), "answer": "В каталоге нет подходящих курсов", "sources": []}
    names = ", ".join(course.title for course, _ in ranked)
    answer = f"По вашему вопросу подходят курсы: {names}."
    if settings.ai_mode == "live":
        from pathlib import Path
        system = Path(__file__).parent.joinpath("prompts/advisor.md").read_text(encoding="utf-8") + " Answer only using the supplied catalog context. Do not invent course IDs."
        context = [{"id": c.id, "title": c.title, "description": c.description, "credits": c.credits, "level": c.level} for c, _ in ranked]
        answer = _complete(system, json.dumps({"question": data.question, "courses": context}, ensure_ascii=False))[:2000]
    return {"mode": settings.ai_mode, "model": _embedding_model_name(), "answer": answer,
            "sources": [{"courseId": course.id, "title": course.title, "score": round(score, 4)} for course, score in ranked]}

@app.get("/courses/{course_id}/similar", response_model=list[SearchResultOut], summary="Get similar courses by embedding similarity", responses=PROBLEM_RESPONSES)
def similar_courses(course_id: str, db: SessionDep, limit: int = Query(default=4, ge=1, le=10)):
    course = db.get(Course, course_id)
    if course is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    vector = _embed_text(course_content(course))
    ranked = [(item, score) for item, vec in _course_vectors(db) if item.id != course_id for score in [similarity(vector, vec)]]
    ranked.sort(key=lambda item: (-item[1], item[0].id))
    return [{"courseId": item.id, "title": item.title, "score": round(score, 4)} for item, score in ranked[:limit]]

@app.get("/courses/{course_id}/lessons", response_model=list[LessonOut], response_model_exclude_none=True, summary="List public lessons or full admin lesson details", responses=PROBLEM_RESPONSES)
def list_lessons(course_id: str, db: SessionDep, user: Annotated[object | None, Depends(get_optional_user)]):
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    stmt = select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.position)
    rows = db.scalars(stmt).all()
    if user and user.role == "admin":
        return [{"id": x.id, "courseId": x.course_id, "position": x.position, "title": x.title, "description": x.description,
                 "durationSeconds": x.duration_seconds, "isPreview": x.is_preview, "hasVideo": x.video_status == "ready",
                 "videoType": x.video_type, "videoSize": x.video_size, "videoStatus": x.video_status,
                 "videoCodec": x.video_codec, "hasPoster": x.poster_key is not None} for x in rows]
    return [{"id": x.id, "courseId": x.course_id, "position": x.position, "title": x.title, "durationSeconds": x.duration_seconds,
             "isPreview": x.is_preview} for x in rows if x.video_status == "ready"]

@app.post("/courses/{course_id}/lessons", status_code=201, response_model=LessonMutationOut, summary="Create a lesson draft", responses=PROBLEM_RESPONSES)
def create_lesson(course_id: str, data: LessonInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    row = services.create_lesson(db, course_id, data.position, data.title, data.description,
                                 data.durationSeconds, data.isPreview)
    return {"id": row.id, "courseId": row.course_id, "position": row.position, "title": row.title}

@app.put("/lessons/{lesson_id}/video", response_model=VideoUploadOut, summary="Stream a validated MP4 or WebM upload",
         responses=PROBLEM_RESPONSES, openapi_extra={"requestBody": {"required": True, "content": {
             "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
             "video/mp4": {"schema": {"type": "string", "format": "binary"}},
             "video/webm": {"schema": {"type": "string", "format": "binary"}},
         }}})
async def upload_video(lesson_id: int, request: Request, background_tasks: BackgroundTasks, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = VIDEO_DIR / f".{uuid.uuid4().hex}.uploading"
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
        content_type = "mp4"
    elif signature.startswith(b"\x1aE\xdf\xa3"):
        content_type = "webm"
    else:
        temp_path.unlink(missing_ok=True)
        raise services.ServiceError("UNSUPPORTED_VIDEO_TYPE", "Only MP4 and WebM videos are supported")
    extension = content_type
    path = VIDEO_DIR / f"{uuid.uuid4().hex}.{extension}"
    old_path = VIDEO_DIR / lesson.video_key if lesson.video_key else None
    old_poster = VIDEO_DIR / lesson.poster_key if lesson.poster_key else None
    try:
        temp_path.replace(path)
        lesson.video_key, lesson.video_type, lesson.video_size = path.name, content_type, size
        lesson.video_status = "processing"
        lesson.video_codec = None
        lesson.poster_key = None
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        db.rollback()
        raise
    if old_path and old_path != path: old_path.unlink(missing_ok=True)
    if old_poster and old_poster != path: old_poster.unlink(missing_ok=True)
    background_tasks.add_task(process_video_file, lesson_id, path.name)
    return {"id": lesson_id, "hasVideo": False, "videoSize": size, "videoStatus": "processing"}


@app.get("/lessons/{lesson_id}/poster", summary="Stream an authorized lesson poster", responses=PROBLEM_RESPONSES)
def read_poster(lesson_id: int, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready" or not lesson.poster_key:
        raise services.ServiceError("VIDEO_NOT_FOUND", "Lesson poster not found")
    lesson_access(db, lesson, user)
    path = VIDEO_DIR / lesson.poster_key
    if not path.is_file():
        raise services.ServiceError("VIDEO_NOT_FOUND", "Lesson poster not found")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})

@app.get("/lessons/{lesson_id}", response_model=LessonOut, response_model_exclude_none=True, summary="Get a lesson after checking access", responses=PROBLEM_RESPONSES)
def get_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if lesson.video_status != "ready" and user.role != "admin":
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    lesson_access(db, lesson, user)
    return {"id": lesson.id, "courseId": lesson.course_id, "position": lesson.position, "title": lesson.title,
            "description": lesson.description, "durationSeconds": lesson.duration_seconds,
            "isPreview": lesson.is_preview, "hasVideo": lesson.video_status == "ready",
            "videoStatus": lesson.video_status, "videoCodec": lesson.video_codec,
            "hasPoster": lesson.poster_key is not None}

@app.put("/lessons/{lesson_id}", response_model=LessonMutationOut, summary="Update a lesson", responses=PROBLEM_RESPONSES)
def update_lesson(lesson_id: int, data: LessonUpdate, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    lesson = services.update_lesson(db, lesson_id, data.model_dump(exclude_unset=True, by_alias=True))
    return {"id": lesson.id, "courseId": lesson.course_id, "position": lesson.position, "title": lesson.title}

@app.delete("/lessons/{lesson_id}", status_code=204, summary="Delete a lesson and its stored video", responses=PROBLEM_RESPONSES)
def delete_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    poster_key = lesson.poster_key
    video_key = services.delete_lesson(db, lesson_id)
    if video_key: (VIDEO_DIR / video_key).unlink(missing_ok=True)
    if poster_key: (VIDEO_DIR / poster_key).unlink(missing_ok=True)

@app.get("/lessons/{lesson_id}/video", response_class=StreamingResponse,
         summary="Stream an authorized video with byte ranges", responses={**PROBLEM_RESPONSES,
             200: {"description": "Full MP4 or WebM video", "content": {
                 "video/mp4": {"schema": {"type": "string", "format": "binary"}},
                 "video/webm": {"schema": {"type": "string", "format": "binary"}},
             }},
             206: {"description": "Requested byte range", "content": {
                 "video/mp4": {"schema": {"type": "string", "format": "binary"}},
                 "video/webm": {"schema": {"type": "string", "format": "binary"}},
             }}})
def read_video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready" or not lesson.video_key:
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")
    lesson_access(db, lesson, user)
    path = VIDEO_DIR / lesson.video_key
    if not path.is_file():
        logger.warning("video_file_missing lesson_id=%s", lesson_id)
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
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(length), "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
    if status == 206: headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    media_type = "video/mp4" if lesson.video_type == "mp4" else "video/webm"
    return StreamingResponse(chunks(), status_code=status, media_type=media_type, headers=headers)

@app.put("/lessons/{lesson_id}/progress", response_model=ProgressToggleOut, summary="Set or clear lesson completion", responses=PROBLEM_RESPONSES)
def set_progress(lesson_id: int, data: ProgressInput, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready" or not lesson.video_key: raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student enrollment required")
    if db.scalar(select(Enrollment.id).where(Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id)) is None:
        raise HTTPException(403, "Student enrollment required")
    item = db.get(LessonProgress, (user.student_id, lesson_id))
    if data.completed and (item is None or item.completed_at is None):
        if item is None:
            item = LessonProgress(student_id=user.student_id, lesson_id=lesson_id, completed_at=datetime.now(UTC))
            db.add(item)
        else:
            item.completed_at = datetime.now(UTC)
    elif not data.completed and item is not None:
        item.completed_at = None
    db.commit()
    certificate = ensure_course_certificate(db, user.student_id, lesson.course_id)
    return {"lessonId": lesson_id, "completed": data.completed,
            "certificate": certificate_payload(certificate) if certificate else None}

def certificate_payload(certificate: Certificate) -> dict:
    return {
        "code": certificate.code,
        "studentName": certificate.student_name,
        "courseId": certificate.course_id,
        "courseTitle": certificate.course_title,
        "completedLessons": certificate.completed_lessons,
        "totalLessons": certificate.total_lessons,
        "issuedAt": certificate.issued_at,
        "revokedAt": certificate.revoked_at,
        "valid": certificate.revoked_at is None,
    }

def ensure_course_certificate(db: Session, student_id: int, course_id: str) -> Certificate | None:
    existing = db.scalar(select(Certificate).where(
        Certificate.student_id == student_id, Certificate.course_id == course_id,
    ))
    if existing is not None:
        return existing

    total = db.scalar(select(func.count(Lesson.id)).where(
        Lesson.course_id == course_id, Lesson.video_status == "ready",
    )) or 0
    if total == 0:
        return None
    completed = db.scalar(
        select(func.count(LessonProgress.lesson_id))
        .join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .where(
            Lesson.course_id == course_id,
            Lesson.video_status == "ready",
            LessonProgress.student_id == student_id,
            LessonProgress.completed_at.is_not(None),
        )
    ) or 0
    if completed < total:
        return None

    course = db.get(Course, course_id)
    student = db.get(Student, student_id)
    if course is None or student is None:
        return None
    for _ in range(3):
        certificate = Certificate(
            code=f"WEB-{secrets.token_hex(16).upper()}",
            student_id=student_id,
            course_id=course_id,
            student_name=student.name,
            course_title=course.title,
            completed_lessons=total,
            total_lessons=total,
        )
        db.add(certificate)
        try:
            db.commit()
            return certificate
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(Certificate).where(
                Certificate.student_id == student_id, Certificate.course_id == course_id,
            ))
            if existing is not None:
                return existing
    raise HTTPException(503, "certificate-unavailable")

@app.get("/courses/{course_id}/progress", response_model=CourseProgressOut, summary="Get student's course progress", responses=PROBLEM_RESPONSES)
def course_progress(course_id: str, db: SessionDep, user: CurrentUser):
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if user.role != "student" or user.student_id is None or db.scalar(select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.student_id == user.student_id)) is None:
        return {"courseId": course_id, "completedLessonIds": [], "completedLessons": 0,
                "totalLessons": 0, "percent": 0, "nextLessonId": None, "certificate": None}
    total = db.scalar(select(func.count(Lesson.id)).where(Lesson.course_id == course_id, Lesson.video_status == "ready")) or 0
    done = db.scalar(select(func.count(LessonProgress.lesson_id)).join(Lesson, Lesson.id == LessonProgress.lesson_id).where(Lesson.course_id == course_id, Lesson.video_status == "ready", LessonProgress.student_id == user.student_id, LessonProgress.completed_at.is_not(None))) if user.student_id else 0
    ids = db.scalars(select(LessonProgress.lesson_id).join(Lesson, Lesson.id == LessonProgress.lesson_id).where(Lesson.course_id == course_id, LessonProgress.student_id == user.student_id, LessonProgress.completed_at.is_not(None), Lesson.video_status == "ready")).all()
    lesson_ids = db.scalars(select(Lesson.id).where(Lesson.course_id == course_id, Lesson.video_status == "ready").order_by(Lesson.position, Lesson.id)).all()
    next_id = next((lid for lid in lesson_ids if lid not in set(ids)), None)
    certificate = ensure_course_certificate(db, user.student_id, course_id)
    return {"courseId": course_id, "completedLessonIds": ids, "completedLessons": done or 0, "totalLessons": total,
            "percent": round(100 * (done or 0) / total) if total else 0, "nextLessonId": next_id,
            "certificate": certificate_payload(certificate) if certificate else None}

@app.get("/certificates/me", response_model=list[CertificateOut], summary="List the current student's course certificates", responses=PROBLEM_RESPONSES)
def my_certificates(db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None:
        raise HTTPException(403, "Student account required")
    return db.scalars(
        select(Certificate).where(Certificate.student_id == user.student_id, Certificate.revoked_at.is_(None)).order_by(Certificate.issued_at.desc())
    ).all()

@app.get("/certificates/{code}", response_model=CertificateVerificationOut, summary="Verify a course certificate by its public code", responses=PROBLEM_RESPONSES)
def verify_certificate(code: str, db: SessionDep):
    normalized_code = code.strip().upper()
    if re.fullmatch(r"WEB-[A-F0-9]{32}", normalized_code) is None:
        raise services.ServiceError("CERTIFICATE_NOT_FOUND", "Certificate not found")
    certificate = db.get(Certificate, normalized_code)
    if certificate is None or certificate.revoked_at is not None:
        raise services.ServiceError("CERTIFICATE_NOT_FOUND", "Certificate not found")
    return {**certificate_payload(certificate), "valid": True}

@app.get("/", response_model=RootOut, summary="Describe the course catalog API")
def read_root():
    return {"message": "Course Catalog API is running"}

@app.get("/me", response_model=UserOut, summary="Get the authenticated user", responses=PROBLEM_RESPONSES)
def me(user: CurrentUser):
    return user

def pagination(page: Annotated[int, Query(ge=1)] = 1,
               page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    return {"offset": (page - 1) * page_size, "limit": page_size}

def course_query():
    lesson_count = select(func.count(Lesson.id)).where(
        Lesson.course_id == Course.id, Lesson.video_status == "ready").correlate(Course).scalar_subquery()
    duration = select(func.coalesce(func.sum(Lesson.duration_seconds), 0)).where(
        Lesson.course_id == Course.id, Lesson.video_status == "ready").correlate(Course).scalar_subquery()
    enrolled = select(func.count(Enrollment.id)).where(
        Enrollment.course_id == Course.id).correlate(Course).scalar_subquery()
    rating_average = select(func.coalesce(func.avg(Review.rating), 0)).where(
        Review.course_id == Course.id, Review.is_hidden.is_(False)).correlate(Course).scalar_subquery()
    rating_count = select(func.count(Review.id)).where(
        Review.course_id == Course.id, Review.is_hidden.is_(False)).correlate(Course).scalar_subquery()
    return select(Course, lesson_count.label("lessons_count"), duration.label("duration_seconds"),
                  enrolled.label("enrolled_count"), rating_average.label("rating_average"),
                  rating_count.label("rating_count")).options(selectinload(Course.tags))


def course_output(row):
    course, lessons_count, duration_seconds, enrolled_count, rating_average, rating_count = row
    return CourseOut(
        id=course.id,
        title=course.title,
        description=course.description,
        credits=course.credits,
        is_elective=course.is_elective,
        likes=course.likes,
        level=course.level,
        lessons_count=lessons_count,
        duration_seconds=duration_seconds,
        enrolled_count=enrolled_count,
        rating_average=round(float(rating_average), 2),
        rating_count=rating_count,
        tags=[tag.slug for tag in course.tags],
    )


@app.get("/courses", response_model=list[CourseOut], summary="List and filter courses")
def list_courses(db: SessionDep, p: Annotated[dict, Depends(pagination)],
                 response: Response,
                 is_elective: bool | None = None,
                 sort: Literal["popular", "title"] = "popular",
                 level: Literal["beginner", "intermediate", "advanced"] | None = None,
                 tag: str | None = Query(default=None, min_length=2, max_length=64),
                 q: str | None = Query(default=None, min_length=2, max_length=100)):
    filters = []
    if is_elective is not None:
        filters.append(Course.is_elective == is_elective)
    if level is not None:
        filters.append(Course.level == level)
    if tag is not None:
        filters.append(Course.tags.any(Tag.slug == tag.casefold()))
    if q is not None:
        pattern = f"%{q.strip()}%"
        filters.append(Course.title.ilike(pattern) | Course.description.ilike(pattern))
    total = db.scalar(select(func.count(Course.id)).where(*filters)) or 0
    response.headers["X-Total-Count"] = str(total)
    order = (Course.title, Course.id) if sort == "title" else (Course.likes.desc(), Course.id)
    rows = db.execute(course_query().where(*filters).order_by(*order).offset(p["offset"]).limit(p["limit"])).all()
    return [course_output(row) for row in rows]

@app.get("/courses/{course_id}", response_model=CourseOut, summary="Get a course")
def get_course(course_id: str, db: SessionDep):
    row = db.execute(course_query().where(Course.id == course_id)).one_or_none()
    if row is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    return course_output(row)

@app.get("/courses/{course_id}/like", response_model=CourseLikeStateOut, summary="Get the signed-in user's like state", responses=PROBLEM_RESPONSES)
def like_state(course_id: str, db: SessionDep, user: CurrentUser):
    course = db.get(Course, course_id)
    if course is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    return {"courseId": course_id, "liked": db.get(CourseLike, (course_id, user.id)) is not None, "likes": course.likes}


@app.post("/courses/{course_id}/like", response_model=CourseOut, summary="Like a course once per account", responses=PROBLEM_RESPONSES)
def like_course(course_id: str, db: SessionDep, user: CurrentUser):
    course = db.get(Course, course_id)
    if course is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if db.get(CourseLike, (course_id, user.id)) is None:
        db.add(CourseLike(course_id=course_id, user_id=user.id))
        course.likes += 1
        db.commit()
        db.refresh(course)
    hub.emit({"type": "course.liked", "courseId": course.id, "likes": course.likes})
    row = db.execute(course_query().where(Course.id == course_id)).one()
    return course_output(row)


@app.delete("/courses/{course_id}/like", response_model=CourseOut, summary="Remove the signed-in user's like", responses=PROBLEM_RESPONSES)
def unlike_course(course_id: str, db: SessionDep, user: CurrentUser):
    course = db.get(Course, course_id)
    if course is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    liked = db.get(CourseLike, (course_id, user.id))
    if liked is not None:
        db.delete(liked)
        course.likes = max(0, course.likes - 1)
        db.commit()
        db.refresh(course)
    hub.emit({"type": "course.updated", "courseId": course.id, "likes": course.likes})
    return course_output(db.execute(course_query().where(Course.id == course_id)).one())

@app.post("/courses", status_code=201, response_model=CourseOut, summary="Create a course", responses=PROBLEM_RESPONSES)
def create_course(data: CourseInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    row = services.create_course(db, data.id, data.title, data.description, data.credits,
                                 data.isElective, data.level)
    refresh_course_embedding(db, row.id)
    return course_output(db.execute(course_query().where(Course.id == row.id)).one())

@app.put("/courses/{course_id}", response_model=CourseOut, summary="Update a course", responses=PROBLEM_RESPONSES)
def update_course(course_id: str, data: CourseUpdate, db: SessionDep, user: CurrentUser):
    require_admin(user)
    updates = data.model_dump(exclude_unset=True, by_alias=True)
    row = services.update_course(db, course_id, updates)
    refresh_course_embedding(db, row.id)
    hub.emit({"type": "course.updated", "courseId": row.id})
    return course_output(db.execute(course_query().where(Course.id == row.id)).one())

@app.delete("/courses/{course_id}", status_code=204, summary="Delete an empty course", responses=PROBLEM_RESPONSES)
def delete_course(course_id: str, db: SessionDep, user: CurrentUser):
    require_admin(user)
    poster_keys = db.scalars(select(Lesson.poster_key).where(Lesson.course_id == course_id, Lesson.poster_key.is_not(None))).all()
    video_keys = services.delete_course(db, course_id)
    for video_key in video_keys: (VIDEO_DIR / video_key).unlink(missing_ok=True)
    for poster_key in poster_keys: (VIDEO_DIR / poster_key).unlink(missing_ok=True)
    hub.emit({"type": "course.deleted", "courseId": course_id})

@app.post("/students", response_model=StudentOut, status_code=201, summary="Create a student profile", responses=PROBLEM_RESPONSES)
def create_student(data: StudentIn, db: SessionDep, user: CurrentUser):
    require_admin(user)
    return services.create_student(db, data.name, data.email)

@app.post("/enrollments", response_model=EnrollmentOut, status_code=201, summary="Enroll a student in a course", responses=PROBLEM_RESPONSES)
def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, data.student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot enroll another student")
    row = services.enroll(db, data.course_id, data.student_id)
    enrolled = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == row.course_id)) or 0
    hub.emit({"type": "enrollment.created", "courseId": row.course_id, "enrolled": enrolled})
    return row

@app.delete("/enrollments/{enrollment_id}", status_code=204, summary="Cancel an enrollment", responses=PROBLEM_RESPONSES)
def delete_enrollment(enrollment_id: int, db: SessionDep, user: CurrentUser):
    row = db.get(Enrollment, enrollment_id)
    if row is None: raise services.ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    if not can_access_student(user, row.student_id): raise HTTPException(403, "Cannot cancel another student's enrollment")
    course_id = services.cancel_enrollment(db, enrollment_id)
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


@app.get("/enrollments", response_model=list[EnrollmentDetail], summary="List all enrollments as admin", responses=PROBLEM_RESPONSES)
def list_enrollments(db: SessionDep, user: CurrentUser):
    require_admin(user)
    return db.execute(enrollment_details()).all()


@app.get("/students/{student_id}", response_model=StudentOut, summary="Get a student profile", responses=PROBLEM_RESPONSES)
def get_student(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot access another student")
    student = db.get(Student, student_id)
    if student is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    return student


@app.get("/students/{student_id}/enrollments", response_model=list[EnrollmentDetail], summary="List a student's enrollments", responses=PROBLEM_RESPONSES)
def list_student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        from fastapi import HTTPException
        raise HTTPException(403, "Cannot access another student's enrollments")
    stmt = enrollment_details().where(Enrollment.student_id == student_id)
    return db.execute(stmt).all()

@app.get("/stats/courses", response_model=list[CourseStats], summary="List public course enrollment counts")
def course_stats(db: SessionDep):
    enrolled = func.count(Enrollment.id).label("enrolled")
    stmt = select(Course.id.label("course_id"), enrolled).outerjoin(Course.enrollments)
    return db.execute(stmt.group_by(Course.id).order_by(enrolled.desc(), Course.id)).all()

@app.get("/favorites", response_model=list[FavoriteCourseOut], summary="List the current student's favorites", responses=PROBLEM_RESPONSES)
def get_favorites(db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    stmt = select(Course.id, Course.title, Course.description, Course.credits, Course.is_elective, Course.likes, Course.level, Favorite.created_at).join(Favorite, Favorite.course_id == Course.id).where(Favorite.student_id == user.student_id).order_by(Favorite.created_at.desc())
    rows = db.execute(stmt).mappings().all()
    return [{"id": row["id"], "title": row["title"], "description": row["description"], "credits": row["credits"],
             "isElective": row["is_elective"], "likes": row["likes"], "level": row["level"], "createdAt": row["created_at"]} for row in rows]

@app.get("/favorites/{course_id}", response_model=FavoriteStateOut, summary="Get favorite state for a course", responses=PROBLEM_RESPONSES)
def favorite_state(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    return {"courseId": course_id, "favorited": bool(db.scalar(select(Favorite.id).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id)))}

@app.post("/favorites/{course_id}", status_code=201, response_model=FavoriteStateOut, summary="Add a course to favorites", responses=PROBLEM_RESPONSES)
def add_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    if db.get(Course, course_id) is None: raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if db.scalar(select(Favorite.id).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id)):
        raise services.ServiceError("ALREADY_FAVORITED", "Course is already in favorites")
    row = Favorite(student_id=user.student_id, course_id=course_id)
    db.add(row); db.commit()
    return {"courseId": course_id, "favorited": True}

@app.delete("/favorites/{course_id}", status_code=204, summary="Remove a course from favorites", responses=PROBLEM_RESPONSES)
def remove_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    if user.role != "student" or user.student_id is None: raise HTTPException(403, "Student account required")
    row = db.scalar(select(Favorite).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id))
    if row is None: raise HTTPException(404, "favorite-not-found")
    db.delete(row); db.commit()
