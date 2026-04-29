from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
REQUIRED_FILES = [
    "backend/main.py",
    "backend/classifier.py",
    "backend/database.py",
    "backend/logger.py",
    "backend/mock_responses.py",
    "backend/seed_data.py",
    "backend/requirements.txt",
    "frontend/index.html",
    "frontend/style.css",
    "frontend/script.js",
    "data/sample_tickets.csv",
    "Dockerfile",
    "docker-compose.yml",
    "setup_and_run.bat",
    "setup_and_run.sh",
    "fix_everything.bat",
    "fix_everything.sh",
    "test_system.py",
    "test_comprehensive.py",
    "auto_screenshots.py",
    "tests/test_comprehensive.py",
    "tests/auto_screenshots.py",
    "README.md",
    "SCREENSHOTS.md",
    ".github/workflows/deploy.yml",
]
REQUIRED_PACKAGES = [
    "fastapi==0.104.1",
    "uvicorn[standard]==0.24.0",
    "sentence-transformers==2.2.2",
    "torch==2.1.0",
    "pandas==2.1.3",
    "numpy==1.24.3",
    "python-multipart==0.0.6",
    "sqlalchemy==2.0.23",
    "pydantic==2.5.0",
    "python-dotenv==1.0.0",
    "jinja2==3.1.2",
    "aiofiles==23.2.1",
    "chardet==5.2.0",
    "scikit-learn==1.3.2",
    "nltk==3.8.1",
    "requests==2.31.0",
    "selenium==4.16.0",
]


def ok(message: str) -> None:
    print(f"OK: {message}")


def fail(message: str) -> None:
    print(f"FAILED: {message}")
    raise AssertionError(message)


def port_open(host: str = "127.0.0.1", port: int = 8000) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex((host, port)) == 0


def check_files() -> None:
    missing = [path for path in REQUIRED_FILES if not (ROOT / path).exists()]
    if missing:
        fail(f"Missing required files: {missing}")
    ok("All required project files exist")


def check_requirements() -> None:
    text = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    missing = [pkg for pkg in REQUIRED_PACKAGES if pkg not in text]
    if missing:
        fail(f"Missing required packages: {missing}")
    ok("requirements.txt contains required exact package versions")


def check_database_and_classifier() -> None:
    test_db = ROOT / "data" / "verify_calder_tickets.db"
    if test_db.exists():
        test_db.unlink()
    os.environ["CALDER_DISABLE_EMBEDDINGS"] = "true"
    os.environ["CALDER_DB_PATH"] = str(test_db)

    from backend.classifier import classifier
    from backend.database import init_db

    init_db()
    result = classifier.classify("The app crashes whenever I open the billing page.")
    if result.category != "Bug Report":
        fail(f"Classifier returned {result.category}, expected Bug Report")
    ok("Database initializes and classifier works")
    if test_db.exists():
        test_db.unlink()


def check_local_api_if_running() -> None:
    if not port_open():
        print("WARN: Local server is not running on port 8000. Run setup_and_run first for live endpoint checks.")
        return
    try:
        with urlopen("http://127.0.0.1:8000/", timeout=3) as response:
            html = response.read().decode("utf-8", errors="ignore")
        if "Calder AI Automation" not in html:
            fail("Frontend did not contain expected title")
        ok("Frontend loads from local server")

        with urlopen("http://127.0.0.1:8000/analytics", timeout=3) as response:
            if response.status != 200:
                fail("/analytics did not return 200")
        ok("API endpoints respond on local server")
    except URLError as exc:
        print(f"WARN: Local API check skipped: {exc}")


def check_git_repository() -> None:
    git_dir = ROOT / ".git"
    if not git_dir.exists():
        print("WARN: Git repository is not initialized yet. Run the GitHub commands in SUBMISSION_READY.md.")
        return

    remote = subprocess.run(
        ["git", "remote", "-v"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if "sohaibAkhlaq/calder-ai-automation" not in remote.stdout:
        print("WARN: GitHub remote is not set to sohaibAkhlaq/calder-ai-automation yet.")
    else:
        ok("GitHub remote is configured")

    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    tracked_files = set(tracked.stdout.splitlines())
    missing_tracked = [path for path in REQUIRED_FILES if path not in tracked_files]
    if missing_tracked:
        print(f"WARN: These required files are not tracked by git yet: {missing_tracked}")
    else:
        ok("Required files are tracked by git")


def main() -> int:
    try:
        check_files()
        check_requirements()
        check_database_and_classifier()
        check_local_api_if_running()
        check_git_repository()
        print("\nDeployment verification complete.")
        return 0
    except Exception as exc:
        print(f"\nVerification failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
