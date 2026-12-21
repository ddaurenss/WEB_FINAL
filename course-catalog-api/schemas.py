import re
from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    TypeAdapter,
    field_validator,
)
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True,
                              validate_by_alias=True, from_attributes=True)
class CourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    lessons_count: int = 0
    duration_seconds: int = 0
    enrolled_count: int = 0
class StudentIn(CamelModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, validate_by_alias=True,
                              from_attributes=True, str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=254, json_schema_extra={"format": "email"})

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        # QA-02 uses the reserved example.test domain so its accounts can never
        # be real mailboxes. Keep normal addresses on Pydantic's EmailStr rules.
        if isinstance(value, str) and len(value) <= 254 and re.fullmatch(r"[^@\s]+@example\.test", value, re.IGNORECASE):
            return value
        return str(TypeAdapter(EmailStr).validate_python(value))
class RegisterIn(StudentIn):
    password: str = Field(min_length=15, max_length=128)
class StudentOut(StudentIn):
    id: int
class EnrollmentIn(CamelModel):
    course_id: str
    student_id: int
class EnrollmentOut(EnrollmentIn):
    id: int
    enrolled_at: datetime
class EnrollmentDetail(EnrollmentOut):
    course_title: str
    student_name: str
class CourseStats(CamelModel):
    course_id: str
    enrolled: int

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    role: str
    student_id: int | None

class ProblemDetails(BaseModel):
    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    errors: list[dict[str, str]] | None = None

class HealthOut(BaseModel):
    status: str

class RootOut(BaseModel):
    message: str

class RegistrationOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    email: str
    role: str
    student_id: int = Field(alias="studentId")
    access_token: str
    token_type: str

class TicketOut(BaseModel):
    ticket: str

class LessonOut(CamelModel):
    id: int
    course_id: str
    position: int
    title: str
    duration_seconds: int
    is_preview: bool
    description: str | None = None
    has_video: bool | None = None
    video_type: str | None = None
    video_size: int | None = None

class LessonMutationOut(CamelModel):
    id: int
    course_id: str
    position: int
    title: str

class VideoUploadOut(CamelModel):
    id: int
    has_video: bool
    video_size: int

class CertificateOut(CamelModel):
    code: str
    student_name: str
    course_id: str
    course_title: str
    completed_lessons: int
    total_lessons: int
    issued_at: datetime

class CertificateVerificationOut(CertificateOut):
    valid: bool

class ProgressToggleOut(CamelModel):
    lesson_id: int
    completed: bool
    certificate: CertificateOut | None = None

class CourseProgressOut(CamelModel):
    course_id: str
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None
    certificate: CertificateOut | None = None

class FavoriteStateOut(CamelModel):
    course_id: str
    favorited: bool

class FavoriteCourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    created_at: datetime

class SearchResultOut(CamelModel):
    course_id: str
    title: str
    score: float

class SemanticSearchOut(BaseModel):
    mode: str
    model: str
    results: list[SearchResultOut]

class RecommendationItemOut(CamelModel):
    course_id: str
    reason: str

class RecommendationOut(BaseModel):
    mode: str
    model: str
    recommendations: list[RecommendationItemOut]

class AskOut(BaseModel):
    mode: str
    model: str
    answer: str
    sources: list[SearchResultOut]
