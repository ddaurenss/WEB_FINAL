"""Optional course discovery, learning, review and certificate routes."""

from __future__ import annotations

import io
import re
from datetime import UTC, datetime
from typing import Annotated

from auth import CurrentUser, require_admin
from db import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import Response as RawResponse
from models import (
    Certificate,
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    LessonTranscriptChunk,
    Review,
    Student,
    Tag,
)
from schemas import (
    AnalyticsCourseOut,
    AnalyticsOut,
    LessonAnswerOut,
    LessonCitationOut,
    LessonQuestionInput,
    PositionInput,
    PositionOut,
    ReviewInput,
    ReviewOut,
    TagInput,
    TagOut,
    TranscriptInput,
    TranscriptOut,
)
from embeddings import similarity
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]
TIME_RE = re.compile(r"^(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})$")


def student_for(user: CurrentUser) -> int:
    if user.role != "student" or user.student_id is None:
        raise HTTPException(403, "Student account required")
    return user.student_id


def require_enrollment(db: Session, course_id: str, student_id: int) -> None:
    if db.scalar(select(Enrollment.id).where(
        Enrollment.course_id == course_id, Enrollment.student_id == student_id,
    )) is None:
        raise HTTPException(403, "Course enrollment required")


@router.post("/courses/{course_id}/certificate", summary="Claim a certificate after completing the course")
def claim_certificate(course_id: str, db: SessionDep, user: CurrentUser):
    student_id = student_for(user)
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    require_enrollment(db, course_id, student_id)
    total = db.scalar(select(func.count(Lesson.id)).where(Lesson.course_id == course_id, Lesson.video_status == "ready")) or 0
    completed = db.scalar(
        select(func.count(LessonProgress.lesson_id)).join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .where(LessonProgress.student_id == student_id, Lesson.course_id == course_id,
               Lesson.video_status == "ready", LessonProgress.completed_at.is_not(None))
    ) or 0
    if total == 0 or completed < total:
        raise HTTPException(409, "Complete all published lessons before claiming a certificate")
    from main import certificate_payload, ensure_course_certificate
    certificate = ensure_course_certificate(db, student_id, course_id)
    if certificate is None or certificate.revoked_at is not None:
        raise HTTPException(409, "Certificate is unavailable or was revoked")
    return certificate_payload(certificate)


def review_dict(review: Review, student_name: str) -> dict:
    return {
        "id": review.id,
        "courseId": review.course_id,
        "studentName": student_name,
        "rating": review.rating,
        "body": review.body,
        "isHidden": review.is_hidden,
        "createdAt": review.created_at,
        "updatedAt": review.updated_at,
    }


@router.get("/tags", response_model=list[TagOut], summary="List course tags")
def list_tags(db: SessionDep):
    return db.scalars(select(Tag).order_by(Tag.name, Tag.id)).all()


@router.post("/tags", response_model=TagOut, status_code=201, summary="Create a course tag")
def create_tag(data: TagInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    tag = Tag(slug=data.slug, name=data.name.strip())
    db.add(tag)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tag slug already exists") from None
    db.refresh(tag)
    return tag


@router.delete("/tags/{tag_id}", status_code=204, summary="Delete a course tag")
def delete_tag(tag_id: int, db: SessionDep, user: CurrentUser):
    require_admin(user)
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(404, "Tag not found")
    db.delete(tag)
    db.commit()
    return Response(status_code=204)


@router.put("/courses/{course_id}/tags", response_model=list[TagOut], summary="Replace a course's tags")
def set_course_tags(
    course_id: str,
    tag_slugs: list[str],
    db: SessionDep,
    user: CurrentUser,
):
    require_admin(user)
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found")
    slugs = list(dict.fromkeys(slug.strip().casefold() for slug in tag_slugs))
    if len(slugs) > 20:
        raise HTTPException(422, "A course can have at most 20 tags")
    tags = db.scalars(select(Tag).where(Tag.slug.in_(slugs)).order_by(Tag.name)).all() if slugs else []
    if len(tags) != len(slugs):
        raise HTTPException(404, "One or more tags were not found")
    course.tags = tags
    db.commit()
    return tags


@router.get("/courses/{course_id}/reviews", response_model=list[ReviewOut], summary="List visible course reviews")
def list_reviews(course_id: str, db: SessionDep):
    if db.get(Course, course_id) is None:
        raise HTTPException(404, "Course not found")
    rows = db.execute(
        select(Review, Student.name)
        .join(Student, Student.id == Review.student_id)
        .where(Review.course_id == course_id, Review.is_hidden.is_(False))
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(100)
    ).all()
    return [review_dict(review, name) for review, name in rows]


@router.get("/courses/{course_id}/reviews/me", response_model=ReviewOut | None, summary="Get the current student's course review")
def my_review(course_id: str, db: SessionDep, user: CurrentUser):
    student_id = student_for(user)
    review = db.scalar(select(Review).where(Review.course_id == course_id, Review.student_id == student_id))
    if review is None:
        return None
    student = db.get(Student, student_id)
    return review_dict(review, student.name if student else "Student")


@router.put("/courses/{course_id}/reviews/me", response_model=ReviewOut, summary="Write or update a course review")
def write_review(course_id: str, data: ReviewInput, db: SessionDep, user: CurrentUser):
    student_id = student_for(user)
    if db.get(Course, course_id) is None:
        raise HTTPException(404, "Course not found")
    require_enrollment(db, course_id, student_id)
    review = db.scalar(select(Review).where(Review.course_id == course_id, Review.student_id == student_id))
    if review is None:
        review = Review(course_id=course_id, student_id=student_id, rating=data.rating, body=data.body.strip())
        db.add(review)
    else:
        review.rating = data.rating
        review.body = data.body.strip()
        review.is_hidden = False
    db.commit()
    db.refresh(review)
    student = db.get(Student, student_id)
    return review_dict(review, student.name if student else "Student")


@router.get("/admin/reviews", response_model=list[ReviewOut], summary="List reviews for moderation")
def moderation_reviews(db: SessionDep, user: CurrentUser):
    require_admin(user)
    rows = db.execute(
        select(Review, Student.name).join(Student, Student.id == Review.student_id)
        .order_by(Review.created_at.desc(), Review.id.desc()).limit(200)
    ).all()
    return [review_dict(review, name) for review, name in rows]


@router.get("/admin/certificates", summary="List issued and revoked certificates")
def admin_certificates(db: SessionDep, user: CurrentUser):
    require_admin(user)
    return db.execute(select(Certificate).order_by(Certificate.issued_at.desc(), Certificate.code)).scalars().all()


@router.patch("/reviews/{review_id}/visibility", response_model=ReviewOut, summary="Hide or show a course review")
def set_review_visibility(review_id: int, is_hidden: bool, db: SessionDep, user: CurrentUser):
    require_admin(user)
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(404, "Review not found")
    review.is_hidden = is_hidden
    db.commit()
    db.refresh(review)
    student = db.get(Student, review.student_id)
    return review_dict(review, student.name if student else "Student")


@router.get("/lessons/{lesson_id}/position", response_model=PositionOut, summary="Get the student's saved playback position")
def get_position(lesson_id: int, db: SessionDep, user: CurrentUser):
    student_id = student_for(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready":
        raise HTTPException(404, "Lesson not found")
    require_enrollment(db, lesson.course_id, student_id)
    progress = db.get(LessonProgress, (student_id, lesson_id))
    return {"lessonId": lesson_id, "positionSeconds": progress.position_seconds if progress else 0,
            "durationSeconds": lesson.duration_seconds}


@router.put("/lessons/{lesson_id}/position", response_model=PositionOut, summary="Save the student's playback position")
def save_position(lesson_id: int, data: PositionInput, db: SessionDep, user: CurrentUser):
    student_id = student_for(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready":
        raise HTTPException(404, "Lesson not found")
    require_enrollment(db, lesson.course_id, student_id)
    progress = db.get(LessonProgress, (student_id, lesson_id))
    position = min(data.position_seconds, max(0, lesson.duration_seconds - 1))
    if progress is None:
        progress = LessonProgress(student_id=student_id, lesson_id=lesson_id, completed_at=None, position_seconds=position)
        db.add(progress)
    else:
        progress.position_seconds = position
    db.commit()
    return {"lessonId": lesson_id, "positionSeconds": position, "durationSeconds": lesson.duration_seconds}


@router.get("/admin/analytics", response_model=AnalyticsOut, summary="Get course and learning analytics")
def analytics(db: SessionDep, user: CurrentUser):
    require_admin(user)
    students = db.scalar(select(func.count(Student.id))) or 0
    courses = db.scalar(select(func.count(Course.id))) or 0
    enrollments = db.scalar(select(func.count(Enrollment.id))) or 0
    course_rows = db.execute(
        select(Course.id, Course.title,
               select(func.count(Enrollment.id)).where(Enrollment.course_id == Course.id).correlate(Course).scalar_subquery(),
               select(func.count(Certificate.code)).where(Certificate.course_id == Course.id, Certificate.revoked_at.is_(None)).correlate(Course).scalar_subquery(),
               select(func.coalesce(func.avg(Review.rating), 0)).where(Review.course_id == Course.id, Review.is_hidden.is_(False)).correlate(Course).scalar_subquery())
        .order_by(Course.title, Course.id)
    ).all()
    progress_rows = db.execute(
        select(
            Enrollment.student_id,
            Enrollment.course_id,
            func.count(func.distinct(Lesson.id)).label("total"),
            func.count(func.distinct(case((LessonProgress.completed_at.is_not(None), Lesson.id)))).label("completed"),
        )
        .join(Lesson, Lesson.course_id == Enrollment.course_id)
        .outerjoin(LessonProgress, (LessonProgress.lesson_id == Lesson.id) & (LessonProgress.student_id == Enrollment.student_id))
        .where(Lesson.video_status == "ready")
        .group_by(Enrollment.student_id, Enrollment.course_id)
    ).all()
    percentages = [completed * 100 / total for _, _, total, completed in progress_rows if total]
    completed_courses = db.scalar(select(func.count(Certificate.code)).where(Certificate.revoked_at.is_(None))) or 0
    return {
        "students": students,
        "courses": courses,
        "enrollments": enrollments,
        "completedCourses": completed_courses,
        "averageProgress": round(sum(percentages) / len(percentages), 1) if percentages else 0,
        "coursesByEnrollment": [
            {"courseId": course_id, "title": title, "enrollments": enrolled,
             "completedStudents": certified, "averageRating": round(float(rating), 2)}
            for course_id, title, enrolled, certified, rating in course_rows
        ],
    }


@router.get("/certificates/{code}/pdf", summary="Download a printable course completion certificate")
def certificate_pdf(code: str, db: SessionDep):
    certificate = db.get(Certificate, code.strip().upper())
    if certificate is None or certificate.revoked_at is not None:
        raise HTTPException(404, "Certificate not found")
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    output = io.BytesIO()
    page = landscape(A4)
    document = canvas.Canvas(output, pagesize=page)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if not pdfmetrics.getRegisteredFontNames() or "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        try:
            pdfmetrics.registerFont(TTFont("DejaVu", font_path))
            font_name = "DejaVu"
        except Exception:
            font_name = "Helvetica"
    else:
        font_name = "DejaVu"
    width, height = page
    document.setTitle(f"Certificate {certificate.code}")
    document.setStrokeColorRGB(0.75, 0.02, 0.08)
    document.setLineWidth(4)
    document.rect(28, 28, width - 56, height - 56)
    document.setFillColorRGB(0.12, 0.12, 0.14)
    document.setFont(font_name, 28)
    document.drawCentredString(width / 2, height - 110, "Certificate of Completion")
    document.setFont(font_name, 15)
    document.drawCentredString(width / 2, height - 170, "This certifies that")
    document.setFillColorRGB(0.75, 0.02, 0.08)
    document.setFont(font_name, 26)
    document.drawCentredString(width / 2, height - 220, certificate.student_name[:100])
    document.setFillColorRGB(0.12, 0.12, 0.14)
    document.setFont(font_name, 15)
    document.drawCentredString(width / 2, height - 270, "successfully completed the course")
    document.setFont(font_name, 20)
    document.drawCentredString(width / 2, height - 315, certificate.course_title[:120])
    document.setFont(font_name, 11)
    document.drawCentredString(width / 2, 85, f"Certificate code: {certificate.code} · Issued: {certificate.issued_at:%Y-%m-%d}")
    document.save()
    return RawResponse(output.getvalue(), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{certificate.code}.pdf"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.post("/certificates/{code}/revoke", summary="Revoke a course certificate")
def revoke_certificate(code: str, db: SessionDep, user: CurrentUser):
    require_admin(user)
    certificate = db.get(Certificate, code.strip().upper())
    if certificate is None:
        raise HTTPException(404, "Certificate not found")
    if certificate.revoked_at is None:
        certificate.revoked_at = datetime.now(UTC)
        db.commit()
    return {"code": certificate.code, "revoked": True, "revokedAt": certificate.revoked_at}


def parse_vtt(raw: str) -> list[tuple[int, int, str]]:
    lines = raw.lstrip("\ufeff").replace("\r", "").split("\n")
    cues: list[tuple[int, int, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line or line == "WEBVTT" or line.startswith(("NOTE", "STYLE", "REGION")):
            index += 1
            continue
        if "-->" not in line and index + 1 < len(lines) and "-->" in lines[index + 1]:
            index += 1
            line = lines[index].strip()
        if "-->" not in line:
            index += 1
            continue
        try:
            start_text, end_text = (part.strip().split()[0] for part in line.split("-->", 1))
            start = _vtt_seconds(start_text)
            end = _vtt_seconds(end_text)
        except (ValueError, IndexError):
            raise HTTPException(422, "Invalid WebVTT timestamp") from None
        index += 1
        text_lines: list[str] = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(lines[index].strip())
            index += 1
        body = re.sub(r"<[^>]+>", "", " ".join(text_lines)).strip()
        if end <= start or not body:
            raise HTTPException(422, "WebVTT cues need text and an increasing time range")
        cues.append((start, end, body[:2000]))
        if len(cues) > 2000:
            raise HTTPException(422, "Transcript has too many cues")
    return cues


def _vtt_seconds(value: str) -> int:
    match = TIME_RE.fullmatch(value)
    if match is None:
        raise ValueError("invalid time")
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2))
    seconds = int(match.group(3))
    if minutes > 59 or seconds > 59:
        raise ValueError("invalid time")
    return hours * 3600 + minutes * 60 + seconds


@router.put("/lessons/{lesson_id}/transcript", summary="Save a timed WebVTT transcript for AI search")
def save_transcript(lesson_id: int, data: TranscriptInput, db: SessionDep, user: CurrentUser):
    require_admin(user)
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(404, "Lesson not found")
    cues = parse_vtt(data.vtt)
    if not cues:
        raise HTTPException(422, "Transcript contains no timed text")
    from main import _embed_text
    new_rows = [
        LessonTranscriptChunk(lesson_id=lesson_id, chunk_index=index, start_seconds=start,
                              end_seconds=end, content=body, embedding=_embed_text(body))
        for index, (start, end, body) in enumerate(cues)
    ]
    db.query(LessonTranscriptChunk).filter(LessonTranscriptChunk.lesson_id == lesson_id).delete(synchronize_session=False)
    db.add_all(new_rows)
    db.commit()
    return {"lessonId": lesson_id, "chunks": len(new_rows)}


@router.get("/lessons/{lesson_id}/transcript", response_model=TranscriptOut, summary="Read a lesson's timed transcript for editing")
def get_transcript(lesson_id: int, db: SessionDep, user: CurrentUser):
    require_admin(user)
    if db.get(Lesson, lesson_id) is None:
        raise HTTPException(404, "Lesson not found")
    rows = db.scalars(select(LessonTranscriptChunk).where(
        LessonTranscriptChunk.lesson_id == lesson_id,
    ).order_by(LessonTranscriptChunk.chunk_index)).all()

    def timestamp(seconds: int) -> str:
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}.000"

    blocks = [f"{timestamp(row.start_seconds)} --> {timestamp(row.end_seconds)}\n{row.content}" for row in rows]
    return {"lessonId": lesson_id, "chunks": len(rows), "vtt": "WEBVTT\n\n" + "\n\n".join(blocks) if rows else ""}


@router.delete("/lessons/{lesson_id}/transcript", status_code=204, summary="Delete a lesson transcript")
def delete_transcript(lesson_id: int, db: SessionDep, user: CurrentUser):
    require_admin(user)
    if db.get(Lesson, lesson_id) is None:
        raise HTTPException(404, "Lesson not found")
    db.query(LessonTranscriptChunk).filter(LessonTranscriptChunk.lesson_id == lesson_id).delete(synchronize_session=False)
    db.commit()
    return Response(status_code=204)


@router.post("/lessons/{lesson_id}/ask", response_model=LessonAnswerOut, summary="Answer a lesson question using timed transcript passages")
def ask_lesson(lesson_id: int, data: LessonQuestionInput, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or lesson.video_status != "ready":
        raise HTTPException(404, "Lesson not found")
    if user.role != "admin":
        student_id = student_for(user)
        require_enrollment(db, lesson.course_id, student_id)
    from main import _ai_allowed, _complete, _embed_text
    _ai_allowed(user)
    query = _embed_text(data.question)
    rows = db.scalars(select(LessonTranscriptChunk).where(
        LessonTranscriptChunk.lesson_id == lesson_id,
    ).order_by(LessonTranscriptChunk.chunk_index)).all()
    ranked = sorted(((row, similarity(query, row.embedding)) for row in rows), key=lambda pair: (-pair[1], pair[0].chunk_index))[:3]
    threshold = 0.10
    relevant = [(row, score) for row, score in ranked if score >= threshold]
    if not relevant:
        return {"mode": "mock" if not settings_live() else "live", "model": "deterministic-transcript-search",
                "answer": "В доступных материалах урока не нашлось фрагмента, который отвечает на этот вопрос.", "citations": []}
    citations = [LessonCitationOut(start_seconds=row.start_seconds, end_seconds=row.end_seconds, text=row.content) for row, _ in relevant]
    if settings_live():
        context = "\n".join(f"[{row.start_seconds}-{row.end_seconds}] {row.content}" for row, _ in relevant)
        answer = _complete(
            "Answer only from the supplied lesson transcript. If it does not answer the question, say so. Do not invent facts or timestamps.",
            f"Lesson: {lesson.title}\nQuestion: {data.question}\nTranscript excerpts:\n{context}",
        ) or relevant[0][0].content
        model = "configured-chat-model"
        mode = "live"
    else:
        answer = "По материалам урока: " + " ".join(row.content for row, _ in relevant)
        model = "deterministic-transcript-search"
        mode = "mock"
    return {"mode": mode, "model": model, "answer": answer[:4000], "citations": citations}


def settings_live() -> bool:
    from config import settings
    return settings.ai_mode == "live"
