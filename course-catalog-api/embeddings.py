"""Dependency-free deterministic hashed bag-of-words vectors for mock AI."""
import hashlib, math, re
from models import Course
DIMENSIONS = 512
MODEL = "mock-hash-bow-v2"
def content(course: Course) -> str:
    tags = ", ".join(tag.name for tag in getattr(course, "tags", []))
    return f"{course.title}\n{course.description}\n{course.level}\n{tags}"
def content_hash(course: Course) -> str:
    return hashlib.sha256(content(course).encode()).hexdigest()
def embed(text: str, dimensions: int = DIMENSIONS) -> list[float]:
    vector = [0.0] * dimensions
    for word in re.findall(r"[\w+#.]{2,}", text.casefold()):
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1 if digest[4] % 2 else -1
    norm = math.sqrt(sum(x*x for x in vector)) or 1
    return [x / norm for x in vector]
def similarity(a: list[float], b: list[float]) -> float:
    if not a or len(a) != len(b): return 0
    return sum(x*y for x, y in zip(a, b))
