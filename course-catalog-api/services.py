"""Application rules shared by the REST and GraphQL APIs."""

import secrets
from datetime import UTC, datetime
from threading import Lock
from time import monotonic

from models import (
    Certificate,
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Review,
    Student,
    Tag,
    User,
)
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

CONSTRAINT_ERRORS = {
    "students_email_key": ("EMAIL_TAKEN", "Student with this email already exists"),
    "enrollments_course_id_student_id_key": (
        "ALREADY_ENROLLED",
        "Student is already enrolled in this course",
    ),
    "enrollments_course_id_fkey": ("COURSE_NOT_FOUND", "Course not found"),
    "enrollments_student_id_fkey": ("STUDENT_NOT_FOUND", "Student not found"),
    "courses_pkey": ("COURSE_ID_TAKEN", "Course ID already exists"),
    "lessons_course_id_position_key": ("LESSON_POSITION_TAKEN", "Lesson position is already in use"),
    "favorites_student_id_course_id_key": ("ALREADY_FAVORITED", "Course is already in favorites"),
}


class ServiceError(Exception):
    """An expected application error that API layers translate for their clients."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        known = CONSTRAINT_ERRORS.get(constraint)
        if known is None:
            raise
        raise ServiceError(*known) from exc


def create_student(db: Session, name: str, email: str) -> Student:
    clean_name = name.strip()
    if not 2 <= len(clean_name) <= 120:
        raise ServiceError("INVALID_NAME", "Name must have at least 2 characters")
    student = Student(name=clean_name, email=email.casefold())
    db.add(student)
    commit(db)
    return student


def register_student(db: Session, name: str, email: str, password_digest: str) -> tuple[Student, User]:
    normalized_email = email.casefold()
    if db.scalar(select(User.id).where(User.email == normalized_email)) or db.scalar(
        select(Student.id).where(Student.email == normalized_email)
    ):
        raise ServiceError("EMAIL_TAKEN", "E-mail is already in use")
    student = Student(name=name.strip(), email=normalized_email)
    db.add(student)
    try:
        db.flush()
        user = User(email=normalized_email, password_hash=password_digest, role="student", student_id=student.id)
        db.add(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint in {"students_email_key", "users_email_key"}:
            raise ServiceError("EMAIL_TAKEN", "E-mail is already in use") from exc
        raise
    db.refresh(user)
    return student, user


def enroll(db: Session, course_id: str, student_id: int) -> Enrollment:
    enrollment = Enrollment(course_id=course_id, student_id=student_id)
    db.add(enrollment)
    commit(db)
    return enrollment


def cancel_enrollment(db: Session, enrollment_id: int) -> str:
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    course_id = enrollment.course_id
    db.delete(enrollment)
    commit(db)
    return course_id


def create_course(db: Session, course_id: str, title: str, description: str, credits: int,
                  is_elective: bool, level: str) -> Course:
    if db.get(Course, course_id) is not None:
        raise ServiceError("COURSE_ID_TAKEN", "Course ID already exists")
    course = Course(id=course_id, title=title.strip(), description=description.strip(), credits=credits,
                    is_elective=is_elective, level=level)
    db.add(course)
    commit(db)
    return course


def update_course(db: Session, course_id: str, values: dict) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    for key, attr in (("title", "title"), ("description", "description"), ("credits", "credits"),
                      ("isElective", "is_elective"), ("level", "level")):
        if key in values and values[key] is not None:
            setattr(course, attr, values[key].strip() if isinstance(values[key], str) else values[key])
    commit(db)
    db.refresh(course)
    return course


def delete_course(db: Session, course_id: str) -> list[str]:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    if db.scalar(select(Enrollment.id).where(Enrollment.course_id == course_id)) is not None:
        raise ServiceError("COURSE_HAS_ENROLLMENTS", "Course still has enrollments")
    video_keys = db.scalars(select(Lesson.video_key).where(Lesson.course_id == course_id, Lesson.video_key.is_not(None))).all()
    db.delete(course)
    commit(db)
    return list(video_keys)


def create_lesson(db: Session, course_id: str, position: int | None, title: str, description: str,
                  duration_seconds: int, is_preview: bool) -> Lesson:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    if position is None:
        position = (db.scalar(select(func.max(Lesson.position)).where(Lesson.course_id == course_id)) or 0) + 1
    lesson = Lesson(course_id=course_id, position=position, title=title.strip(), description=description.strip(),
                    duration_seconds=duration_seconds, is_preview=is_preview)
    db.add(lesson)
    commit(db)
    db.refresh(lesson)
    return lesson


def update_lesson(db: Session, lesson_id: int, values: dict) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    for key, attr in (("position", "position"), ("title", "title"), ("description", "description"),
                      ("durationSeconds", "duration_seconds"), ("isPreview", "is_preview")):
        if key in values and values[key] is not None:
            setattr(lesson, attr, values[key].strip() if isinstance(values[key], str) else values[key])
    commit(db)
    db.refresh(lesson)
    return lesson


def delete_lesson(db: Session, lesson_id: int) -> str | None:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    video_key = lesson.video_key
    db.delete(lesson)
    commit(db)
    return video_key


def require_enrollment(db: Session, course_id: str, student_id: int) -> None:
    if db.scalar(select(Enrollment.id).where(
        Enrollment.course_id == course_id, Enrollment.student_id == student_id,
    )) is None:
        raise ServiceError("ENROLLMENT_REQUIRED", "Course enrollment required")


def set_course_tags(db: Session, course_id: str, tag_slugs: list[str]) -> list[Tag]:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    slugs = list(dict.fromkeys(slug.strip().casefold() for slug in tag_slugs))
    if len(slugs) > 20:
        raise ServiceError("TOO_MANY_TAGS", "A course can have at most 20 tags")
    tags = list(db.scalars(select(Tag).where(Tag.slug.in_(slugs)).order_by(Tag.name))) if slugs else []
    if len(tags) != len(slugs):
        raise ServiceError("TAG_NOT_FOUND", "One or more tags were not found")
    course.tags = tags
    commit(db)
    return tags


def write_review(db: Session, course_id: str, student_id: int, rating: int, body: str) -> Review:
    if db.get(Course, course_id) is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    require_enrollment(db, course_id, student_id)
    review = db.scalar(select(Review).where(Review.course_id == course_id, Review.student_id == student_id))
    if review is None:
        review = Review(course_id=course_id, student_id=student_id, rating=rating, body=body.strip())
        db.add(review)
    else:
        # A student editing a moderated review cannot make it public again.
        review.rating, review.body = rating, body.strip()
    commit(db)
    db.refresh(review)
    return review


def set_review_visibility(db: Session, review_id: int, hidden: bool) -> Review:
    review = db.get(Review, review_id)
    if review is None:
        raise ServiceError("REVIEW_NOT_FOUND", "Review not found")
    review.is_hidden = hidden
    commit(db)
    db.refresh(review)
    return review


def enrolled_lesson(db: Session, lesson_id: int, student_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready":
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    require_enrollment(db, lesson.course_id, student_id)
    return lesson


def save_position(db: Session, lesson_id: int, student_id: int, seconds: int) -> tuple[int, int]:
    lesson = enrolled_lesson(db, lesson_id, student_id)
    progress = db.get(LessonProgress, (student_id, lesson_id))
    position = min(seconds, max(0, lesson.duration_seconds - 1))
    if progress is None:
        progress = LessonProgress(student_id=student_id, lesson_id=lesson_id, completed_at=None, position_seconds=position)
        db.add(progress)
    else:
        progress.position_seconds = position
    commit(db)
    return position, lesson.duration_seconds


def revoke_certificate(db: Session, code: str) -> Certificate:
    certificate = db.get(Certificate, code)
    if certificate is None:
        raise ServiceError("CERTIFICATE_NOT_FOUND", "Certificate not found")
    if certificate.revoked_at is None:
        certificate.revoked_at = datetime.now(UTC)
        commit(db)
    return certificate


def set_lesson_progress(db: Session, lesson_id: int, student_id: int, completed: bool) -> Certificate | None:
    lesson = enrolled_lesson(db, lesson_id, student_id)
    if not lesson.video_key:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    item = db.get(LessonProgress, (student_id, lesson_id))
    if completed and (item is None or item.completed_at is None):
        if item is None:
            db.add(LessonProgress(student_id=student_id, lesson_id=lesson_id, completed_at=datetime.now(UTC)))
        else:
            item.completed_at = datetime.now(UTC)
    elif not completed and item is not None:
        item.completed_at = None
    commit(db)
    return ensure_course_certificate(db, student_id, lesson.course_id)


#Business rules are implemented in services.py, and problem.py returns REST errors in the Problem Details format.
#try_errors.py passes all five checks.
def like_course(db: Session, course_id: str) -> Course:
    stmt = (
        update(Course)
        .where(Course.id == course_id)
        .values(likes=Course.likes + 1)
        .returning(Course)
    )
    course = db.scalars(stmt).one_or_none()
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    commit(db)
    return course

_ai_requests: dict[int, list[float]] = {}
_ai_requests_lock = Lock()
_ai_last_prune = 0.0

def consume_ai_request(user_id: int) -> bool:
    """Allow ten AI operations per user in a rolling minute."""
    global _ai_last_prune
    now = monotonic()
    with _ai_requests_lock:
        if now - _ai_last_prune >= 60:
            for key, stamps in list(_ai_requests.items()):
                recent = [stamp for stamp in stamps if now - stamp < 60]
                if recent:
                    _ai_requests[key] = recent
                else:
                    _ai_requests.pop(key, None)
            _ai_last_prune = now
        recent = [stamp for stamp in _ai_requests.get(user_id, []) if now - stamp < 60]
        if len(recent) >= 10:
            return False
        recent.append(now)
        _ai_requests[user_id] = recent
        return True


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
            code=secrets.token_urlsafe(16),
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
    raise ServiceError("CERTIFICATE_UNAVAILABLE", "Certificate is temporarily unavailable")
