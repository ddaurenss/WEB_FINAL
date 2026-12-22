"""Validate uploaded media and create a seekable duration and preview poster."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import uuid
from pathlib import Path

from db import SessionLocal
from media_storage import (
    database_storage,
    media_exists,
    media_size,
    read_media,
    remove_media,
    store_file,
)
from models import Lesson

logger = logging.getLogger("course_catalog.video")
VIDEO_DIR = Path(os.getenv("VIDEO_DIR", "/data/videos"))


def process_video_file(lesson_id: int, video_key: str) -> None:
    source = VIDEO_DIR / video_key
    poster_dir = VIDEO_DIR / "posters"
    poster_dir.mkdir(parents=True, exist_ok=True)
    poster_key = f"posters/{uuid.uuid4().hex}.jpg"
    poster_path = VIDEO_DIR / poster_key
    try:
        if database_storage() and not source.is_file():
            with SessionLocal() as db:
                if media_exists(db, video_key):
                    size = media_size(db, video_key)
                    with source.open("wb") as output:
                        for chunk in read_media(video_key, 0, size):
                            output.write(chunk)
        if not source.is_file():
            raise ValueError("uploaded video is missing")
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name:format=duration", "-of", "json", str(source)],
            check=True, capture_output=True, text=True, timeout=30,
        )
        metadata = json.loads(probe.stdout)
        streams = metadata.get("streams") or []
        duration = float((metadata.get("format") or {}).get("duration", 0))
        if not streams or not 0 < duration <= 21600:
            raise ValueError("video stream or supported duration is missing")
        codec = str(streams[0].get("codec_name", "unknown"))[:40]
        timestamp = max(0.1, min(2.0, duration / 4))
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(timestamp),
             "-i", str(source), "-frames:v", "1", "-vf", "scale=960:-2:force_original_aspect_ratio=decrease",
             "-q:v", "4", str(poster_path)],
            check=True, capture_output=True, timeout=30,
        )
        if not poster_path.is_file() or not 128 <= poster_path.stat().st_size <= 2 * 1024 * 1024:
            raise ValueError("poster could not be created")
        with SessionLocal() as db:
            lesson = db.get(Lesson, lesson_id)
            if lesson is None or lesson.video_key != video_key:
                poster_path.unlink(missing_ok=True)
                return
            if database_storage():
                if not media_exists(db, video_key):
                    store_file(db, video_key, source)
                store_file(db, poster_key, poster_path)
            old_poster = VIDEO_DIR / lesson.poster_key if lesson.poster_key else None
            lesson.duration_seconds = max(1, min(21600, int(duration + 0.999)))
            lesson.video_codec = codec
            lesson.poster_key = poster_key
            lesson.video_status = "ready"
            db.commit()
            if old_poster and old_poster != poster_path:
                old_poster.unlink(missing_ok=True)
    except Exception as exc:  # noqa: BLE001 - clean up every failed background job
        poster_path.unlink(missing_ok=True)
        source.unlink(missing_ok=True)
        with SessionLocal() as db:
            lesson = db.get(Lesson, lesson_id)
            if lesson is not None and lesson.video_key == video_key:
                remove_media(db, video_key)
                lesson.video_key = None
                lesson.video_type = None
                lesson.video_size = None
                lesson.video_status = "failed"
                lesson.video_codec = None
                lesson.poster_key = None
                db.commit()
        logger.warning("video_processing_failed lesson_id=%s reason=%s", lesson_id, type(exc).__name__)
