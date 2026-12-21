"""Root entry point required by QA-01; API checks live beside the API code."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).parent / "course-catalog-api" / "check_all.py"), run_name="__main__")
