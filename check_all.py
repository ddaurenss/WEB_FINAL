"""Run the full QA suite inside the already healthy API container."""

import subprocess
import sys
import os

environment = os.environ.copy()
environment.setdefault("WEB_URL", "http://web:3000")
pass_through = [
    f"{name}={environment[name]}"
    for name in ("API_URL", "WEB_URL", "WS_URL", "MAX_VIDEO_MB")
    if name in environment
]
result = subprocess.run(
    ["docker", "compose", "exec", "-T", "api", "env", *pass_through, "python", "check_all.py"],
    check=False,
)
sys.exit(result.returncode)
