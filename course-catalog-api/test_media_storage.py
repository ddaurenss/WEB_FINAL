"""PostgreSQL integration checks for media that survives an ephemeral filesystem."""

import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import media_storage as media
from config import settings
from db import SessionLocal


class MediaStorageTest(unittest.TestCase):
    def test_chunked_ranges_survive_source_removal(self):
        key = f"test-{uuid.uuid4().hex}.mp4"
        content = bytes(range(256)) * (media.CHUNK_SIZE // 128 + 5)
        with patch.object(settings, "media_storage", "database"):
            try:
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "video"
                    path.write_bytes(content)
                    with SessionLocal() as db:
                        media.store_file(db, key, path)
                        db.commit()
                with SessionLocal() as db:
                    self.assertTrue(media.media_exists(db, key))
                    self.assertEqual(media.media_size(db, key), len(content))
                start = media.CHUNK_SIZE - 7
                self.assertEqual(b"".join(media.read_media(key, start, 31)), content[start:start + 31])
                self.assertEqual(b"".join(media.read_media(key, 0, len(content))), content)
            finally:
                with SessionLocal() as db:
                    media.remove_media(db, key)
                    db.commit()
            with SessionLocal() as db:
                self.assertFalse(media.media_exists(db, key))


if __name__ == "__main__":
    unittest.main()
