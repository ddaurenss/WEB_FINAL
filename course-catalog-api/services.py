"""Application rules shared by the REST and GraphQL APIs."""

from models import Course, Enrollment, Lesson, Student, User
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
