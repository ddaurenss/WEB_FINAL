"""GraphQL schema served alongside the REST API."""

from collections import defaultdict
from datetime import datetime
from typing import Annotated

import services
import strawberry
from auth import can_access_student, get_optional_user
from config import settings
from db import get_db
from fastapi import Depends
from graphql import GraphQLError
from models import Course, Enrollment, Lesson, LessonProgress, Student, User
from realtime import hub
from sqlalchemy import and_, func, select, tuple_
from sqlalchemy.orm import Session
from strawberry.dataloader import DataLoader
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.permission import BasePermission
from strawberry.types import Info


#I limit query depth and aliases, validate arguments, hide internal error details, and control introspection with a setting
def batch_loader(db: Session, column, many: bool = False) -> DataLoader:
    """Load rows in one query and return one result for every key, in key order."""
    model = column.class_

    async def load(keys: list) -> list:
        rows = db.scalars(select(model).where(column.in_(keys))).all()
        groups = defaultdict(list)
        for row in rows:
            groups[getattr(row, column.key)].append(row)
        if many:
            return [groups[key] for key in keys]
        return [groups[key][0] if groups[key] else None for key in keys]

    return DataLoader(load_fn=load)


class Context(BaseContext):
    def __init__(self, db: Session, user: User | None):
        super().__init__()
        self.db = db
        self.user = user
        self.course_loader = batch_loader(db, Course.id)
        self.student_loader = batch_loader(db, Student.id)
        self.enrollments_of_course = batch_loader(db, Enrollment.course_id, many=True)
        self.enrollments_of_student = batch_loader(db, Enrollment.student_id, many=True)
        self.lessons_by_course = self._lessons_loader()
        self.course_metrics = self._course_metrics_loader()
        self.progress_by_enrollment = self._progress_loader()

    def _lessons_loader(self) -> DataLoader:
        async def load(course_ids: list[str]) -> list[list[Lesson]]:
            rows = self.db.scalars(
                select(Lesson)
                .where(Lesson.course_id.in_(course_ids), Lesson.video_key.is_not(None))
                .order_by(Lesson.course_id, Lesson.position, Lesson.id)
            ).all()
            groups: dict[str, list[Lesson]] = defaultdict(list)
            for lesson in rows:
                groups[lesson.course_id].append(lesson)
            return [groups[key] for key in course_ids]

        return DataLoader(load_fn=load)

    def _course_metrics_loader(self) -> DataLoader:
        async def load(course_ids: list[str]) -> list[dict[str, int]]:
            lesson_count = select(func.count(Lesson.id)).where(
                Lesson.course_id == Course.id, Lesson.video_key.is_not(None)
            ).correlate(Course).scalar_subquery()
            duration = select(func.coalesce(func.sum(Lesson.duration_seconds), 0)).where(
                Lesson.course_id == Course.id, Lesson.video_key.is_not(None)
            ).correlate(Course).scalar_subquery()
            enrolled = select(func.count(Enrollment.id)).where(
                Enrollment.course_id == Course.id
            ).correlate(Course).scalar_subquery()
            rows = self.db.execute(
                select(Course.id, lesson_count, duration, enrolled).where(Course.id.in_(course_ids))
            ).all()
            values = {row[0]: {"lessons_count": row[1], "duration_seconds": row[2], "enrolled_count": row[3]} for row in rows}
            return [values.get(key, {"lessons_count": 0, "duration_seconds": 0, "enrolled_count": 0}) for key in course_ids]

        return DataLoader(load_fn=load)

    def _progress_loader(self) -> DataLoader:
        async def load(keys: list[tuple[int, str]]) -> list["CourseProgressType"]:
            if not keys:
                return []
            rows = self.db.execute(
                select(Enrollment.student_id, Enrollment.course_id, Lesson.id, LessonProgress.completed_at)
                .join(Lesson, and_(Lesson.course_id == Enrollment.course_id, Lesson.video_key.is_not(None)))
                .outerjoin(LessonProgress, and_(LessonProgress.lesson_id == Lesson.id,
                                                LessonProgress.student_id == Enrollment.student_id))
                .where(tuple_(Enrollment.student_id, Enrollment.course_id).in_(keys))
                .order_by(Enrollment.student_id, Enrollment.course_id, Lesson.position, Lesson.id)
            ).all()
            grouped: dict[tuple[int, str], list[tuple[int, datetime | None]]] = {key: [] for key in keys}
            for student_id, course_id, lesson_id, completed_at in rows:
                grouped[(student_id, course_id)].append((lesson_id, completed_at))
            result = []
            for key in keys:
                items = grouped[key]
                completed = [lesson_id for lesson_id, completed_at in items if completed_at is not None]
                next_id = next((lesson_id for lesson_id, completed_at in items if completed_at is None), None)
                total = len(items)
                result.append(CourseProgressType(
                    completed_lesson_ids=[strawberry.ID(str(lesson_id)) for lesson_id in completed],
                    completed_lessons=len(completed), total_lessons=total,
                    percent=round(100 * len(completed) / total) if total else 0,
                    next_lesson_id=strawberry.ID(str(next_id)) if next_id is not None else None,
                ))
            return result

        return DataLoader(load_fn=load)


def get_context(db: Annotated[Session, Depends(get_db)], user: Annotated[User | None, Depends(get_optional_user)]) -> Context:
    return Context(db, user)

class IsAuthenticated(BasePermission):
    message = "Authentication required"
    def has_permission(self, source, info: Info, **kwargs) -> bool:
        return info.context.user is not None

class IsAdmin(BasePermission):
    message = "Admin role required"
    def has_permission(self, source, info: Info, **kwargs) -> bool:
        return bool(info.context.user and info.context.user.role == "admin")

class IsSelfOrAdmin(BasePermission):
    message = "Not allowed to read this field"
    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return bool(user and can_access_student(user, int(source.id)))


def check_limit(limit: int) -> int:
    if not 1 <= limit <= 100:
        raise GraphQLError("limit must be between 1 and 100")
    return limit


def parse_id(value: strawberry.ID) -> int:
    try:
        return int(value)
    except ValueError:
        raise GraphQLError(f"Invalid ID: {value!r}") from None


def should_mask(error: GraphQLError) -> bool:
    """Hide unexpected resolver exceptions, but keep validation errors readable."""
    original = error.original_error
    return original is not None and not isinstance(original, GraphQLError)


@strawberry.type(name="Lesson")
class LessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str

    @strawberry.field
    async def lessons(self, info: Info) -> list[LessonType]:
        return await info.context.lessons_by_course.load(str(self.id))

    @strawberry.field
    async def lessons_count(self, info: Info) -> int:
        metrics = await info.context.course_metrics.load(str(self.id))
        return metrics["lessons_count"]

    @strawberry.field
    async def duration_seconds(self, info: Info) -> int:
        metrics = await info.context.course_metrics.load(str(self.id))
        return metrics["duration_seconds"]

    @strawberry.field
    async def enrolled_count(self, info: Info) -> int:
        metrics = await info.context.course_metrics.load(str(self.id))
        return metrics["enrolled_count"]

    @strawberry.field
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        if not info.context.user or info.context.user.role != "admin":
            raise GraphQLError("Admin role required")
        return await info.context.enrollments_of_course.load(str(self.id))


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str
    email: str | None = strawberry.field(permission_classes=[IsSelfOrAdmin])

    @strawberry.field
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        if not info.context.user or not can_access_student(info.context.user, int(self.id)):
            raise GraphQLError("Cannot access another student's enrollments")
        return await info.context.enrollments_of_student.load(int(self.id))


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def progress(self, info: Info) -> "CourseProgressType":
        return await info.context.progress_by_enrollment.load((self.student_id, self.course_id))

    @strawberry.field
    async def course(self, info: Info) -> CourseType:
        return await info.context.course_loader.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info) -> StudentType:
        if not info.context.user or not can_access_student(info.context.user, self.student_id):
            raise GraphQLError("Cannot access another student")
        return await info.context.student_loader.load(self.student_id)


@strawberry.type
class CourseProgressType:
    completed_lesson_ids: list[strawberry.ID]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None


@strawberry.type
class Query:
    @strawberry.field(permission_classes=[IsAuthenticated])
    def me(self, info: Info) -> "MeType":
        return info.context.user
    @strawberry.field
    def courses(
        self, info: Info, is_elective: bool | None = None, limit: int = 20
    ) -> list[CourseType]:
        stmt = select(Course).order_by(Course.likes.desc(), Course.id).limit(check_limit(limit))
        if is_elective is not None:
            stmt = stmt.where(Course.is_elective == is_elective)
        return info.context.db.scalars(stmt).all()

    @strawberry.field
    def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        return info.context.db.get(Course, str(id))

    @strawberry.field(permission_classes=[IsAdmin])
    def students(self, info: Info, limit: int = 20) -> list[StudentType]:
        stmt = select(Student).order_by(Student.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()

    @strawberry.field(permission_classes=[IsAuthenticated])
    def student(self, info: Info, id: strawberry.ID) -> StudentType | None:
        student = info.context.db.get(Student, parse_id(id))
        if student is not None and (not info.context.user or not can_access_student(info.context.user, student.id)):
            raise GraphQLError("Cannot access another student's profile")
        return student

    @strawberry.field(permission_classes=[IsAdmin])
    def enrollments(self, info: Info, limit: int = 20) -> list[EnrollmentType]:
        stmt = select(Enrollment).order_by(Enrollment.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()


@strawberry.type
class UserError:
    code: str
    message: str

@strawberry.type(name="Me")
class MeType:
    id: strawberry.ID
    email: str
    role: str
    student_id: strawberry.ID | None


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.input
class CreateStudentInput:
    name: str
    email: str


@strawberry.type
class CreateStudentPayload:
    student: StudentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


def as_user_errors(err: services.ServiceError) -> list[UserError]:
    return [UserError(code=err.code, message=err.message)]


@strawberry.type
class Mutation:
    @strawberry.mutation
    def create_student(
        self, info: Info, input: CreateStudentInput
    ) -> CreateStudentPayload:
        if not info.context.user or info.context.user.role != "admin":
            raise GraphQLError("Admin role required")
        try:
            student = services.create_student(
                info.context.db, input.name, input.email
            )
        except services.ServiceError as err:
            return CreateStudentPayload(user_errors=as_user_errors(err))
        return CreateStudentPayload(student=student)

    @strawberry.mutation
    def enroll(self, info: Info, input: EnrollInput) -> EnrollPayload:
        if not info.context.user:
            raise GraphQLError("Authentication required")
        if not can_access_student(info.context.user, parse_id(input.student_id)):
            raise GraphQLError("Cannot enroll another student")
        try:
            enrollment = services.enroll(
                info.context.db, str(input.course_id), parse_id(input.student_id)
            )
        except services.ServiceError as err:
            return EnrollPayload(user_errors=as_user_errors(err))
        enrolled = info.context.db.scalar(
            select(func.count(Enrollment.id)).where(Enrollment.course_id == str(input.course_id))
        ) or 0
        hub.emit({"type": "enrollment.created", "courseId": str(input.course_id), "enrolled": enrolled})
        return EnrollPayload(enrollment=enrollment)

    @strawberry.mutation
    def like_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        if not info.context.user:
            raise GraphQLError("Authentication required")
        try:
            course = services.like_course(info.context.db, str(id))
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))
        hub.emit({"type": "course.liked", "courseId": course.id, "likes": course.likes})
        return LikePayload(course=course)


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(should_mask_error=should_mask),
]
if settings.env == "production" or not settings.graphql_introspection:
    extensions.append(DisableIntrospection())

schema = strawberry.Schema(query=Query, mutation=Mutation, extensions=extensions)
graphql_app = GraphQLRouter(schema, context_getter=get_context)
