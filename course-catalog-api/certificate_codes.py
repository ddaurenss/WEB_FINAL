"""Validate new case-sensitive codes while preserving older certificate links."""
import re


def normalize_code(value: str) -> str | None:
    code = value.strip()
    if re.fullmatch(r"WEB-[A-Fa-f0-9]{32}", code, re.IGNORECASE):
        return code.upper()
    if re.fullmatch(r"[A-Za-z0-9_-]{22}", code):
        return code
    return None
