"""REST error responses in the Problem Details format (RFC 9457)."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from services import ServiceError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

BASE = "https://example.com/problems/"#problems
logger = logging.getLogger("course_catalog.errors")
PROBLEMS = {
    "EMAIL_TAKEN": (409, "email-taken", "Email already in use"),
    "ALREADY_ENROLLED": (409, "already-enrolled", "Already enrolled"),
    "COURSE_NOT_FOUND": (404, "course-not-found", "Course not found"),
    "STUDENT_NOT_FOUND": (404, "student-not-found", "Student not found"),
    "INVALID_NAME": (422, "invalid-name", "Invalid name"),
    "LESSON_NOT_FOUND": (404, "lesson-not-found", "Lesson not found"),
    "CERTIFICATE_NOT_FOUND": (404, "certificate-not-found", "Certificate not found"),
    "VIDEO_NOT_FOUND": (404, "video-not-found", "Video not found"),
    "ENROLLMENT_NOT_FOUND": (404, "enrollment-not-found", "Enrollment not found"),
    "COURSE_ID_TAKEN": (409, "course-id-taken", "Course ID already exists"),
    "COURSE_HAS_ENROLLMENTS": (409, "course-has-enrollments", "Course still has enrollments"),
    "VIDEO_TOO_LARGE": (413, "video-too-large", "Video exceeds the upload limit"),
    "UNSUPPORTED_VIDEO_TYPE": (415, "unsupported-video-type", "Only MP4 and WebM videos are supported"),
    "ALREADY_FAVORITED": (409, "already-favorited", "Course is already in favorites"),
    "LESSON_POSITION_TAKEN": (409, "lesson-position-taken", "Lesson position is already in use"),
}



def problem(
    request: Request,
    status: int,
    title: str,
    detail: str | None = None,
    type: str = "about:blank",
    headers: dict | None = None,
    **extra,
) -> JSONResponse:
    body = {"type": type, "title": title, "status": status}
    if detail is not None:
        body["detail"] = detail
    body["instance"] = request.url.path
    body.update(extra)
    return JSONResponse(
        body,
        status_code=status,
        headers=headers,
        media_type="application/problem+json",
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def on_service_error(request: Request, exc: ServiceError):
        status, slug, title = PROBLEMS[exc.code]
        return problem(
            request,
            status,
            title,
            detail=exc.message,
            type=BASE + slug,
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code in {401, 403, 429}:
            logger.warning(
                "request_rejected status=%s path=%s user_id=%s ip=%s",
                exc.status_code,
                request.url.path,
                getattr(request.state, "user_id", None) or "anonymous",
                request.client.host if request.client else "unknown",
            )
        phrase = HTTPStatus(exc.status_code).phrase
        detail = exc.detail if exc.detail != phrase else None
        return problem(
            request,
            exc.status_code,
            phrase,
            detail=detail,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(part) for part in err["loc"][1:]),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        return problem(
            request,
            422,
            "Validation failed",
            detail=f"{len(errors)} invalid value(s) in the request",
            type=BASE + "validation-error",
            errors=errors,
        )

    @app.exception_handler(OperationalError)
    async def on_database_unavailable(request: Request, exc: OperationalError):
        logger.error("database_unavailable path=%s error_type=%s", request.url.path, type(exc).__name__)
        return problem(request, 503, "Service Unavailable", "Database is temporarily unavailable",
                       type=BASE + "database-unavailable")

    @app.exception_handler(Exception)
    async def on_unexpected_error(request: Request, exc: Exception):
        logger.error("unexpected_error path=%s error_type=%s", request.url.path, type(exc).__name__)
        return problem(request, 500, "Internal Server Error", "An unexpected error occurred",
                       type=BASE + "internal-error")
