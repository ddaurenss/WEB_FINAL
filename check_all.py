"""Run the black-box suite against a running stack.

Install httpx and websockets, then run python check_all.py.
API_URL, WEB_URL, WS_URL and MAX_VIDEO_MB can override local defaults.
"""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parent / "course-catalog-api" / "check_all.py"), run_name="__main__")
