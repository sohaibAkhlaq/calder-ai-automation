from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
TEST_DB = ROOT / "data" / "test_calder_tickets.db"

os.environ["CALDER_DISABLE_EMBEDDINGS"] = "true"
os.environ["CALDER_DB_PATH"] = str(TEST_DB)


def print_ok(message: str) -> None:
    print(f"OK: {message}")


def print_fail(message: str) -> None:
    print(f"FAILED: {message}")


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print_ok(message)


def reset_database() -> None:
    if TEST_DB.exists():
        TEST_DB.unlink()


def find_free_port() -> int:
    for port in range(8100, 8120):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free test port found.")


def wait_for_server(base_url: str, timeout: int = 20) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(f"{base_url}/analytics", timeout=2) as response:
                if response.status == 200:
                    return
        except URLError:
            time.sleep(0.5)
    raise RuntimeError("FastAPI server did not start in time.")


def request_json(base_url: str, path: str) -> dict:
    with urlopen(f"{base_url}{path}", timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def request_text(base_url: str, path: str) -> str:
    with urlopen(f"{base_url}{path}", timeout=8) as response:
        return response.read().decode("utf-8", errors="ignore")


def post_json(base_url: str, path: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = Request(
        f"{base_url}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


def start_server(port: int) -> subprocess.Popen:
    env = os.environ.copy()
    env["CALDER_DISABLE_EMBEDDINGS"] = "true"
    env["CALDER_DB_PATH"] = str(TEST_DB)
    kwargs = {
        "cwd": ROOT,
        "env": env,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "text": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        **kwargs,
    )


def stop_server(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    reset_database()
    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = start_server(port)

    try:
        wait_for_server(base_url)
        print_ok("Backend running")

        frontend = request_text(base_url, "/")
        assert_true("Calder AI Automation" in frontend, "Frontend loads correctly")

        classify_payload = post_json(
            base_url,
            "/classify",
            {"text": "The app crashes with a 500 error every time I open invoices."},
        )
        assert_true(classify_payload["category"] == "Bug Report", "/classify endpoint responds")
        assert_true("suggested_response" in classify_payload, "Suggested response is generated")

        samples = [
            ("The app crashes with a 500 error when I open invoices.", "Bug Report"),
            ("How do I reset my password?", "Inquiry"),
            ("Thank you, your support team was excellent.", "Thank You"),
            ("Please add dark mode to the dashboard.", "Feature Request"),
            ("I was charged twice and I want a refund.", "Complaint"),
            ("CSV upload button is broken and fails in Chrome.", "Bug Report"),
            ("Where can I download my latest invoice?", "Inquiry"),
            ("I suggest you add Slack notifications for urgent tickets.", "Feature Request"),
            ("Your support response was late and I am disappointed.", "Complaint"),
            ("I appreciate the quick fix. Good job!", "Thank You"),
        ]

        correct = 0
        for text, expected in samples:
            category = post_json(base_url, "/classify", {"text": text})["category"]
            if category == expected:
                correct += 1
            else:
                print(f"Mismatch: expected={expected} actual={category} text={text}")

        assert_true(correct >= 9, f"Classification accuracy: {correct}/10 correct")

        submit_payload = post_json(
            base_url,
            "/submit-ticket",
            {
                "customer_email": "qa@example.com",
                "text": "Your app crashed five times today. Fix it ASAP!",
            },
        )
        assert_true(submit_payload["ticket_id"].startswith("TKT"), "/submit-ticket endpoint responds")
        assert_true(submit_payload["classification"]["category"] == "Bug Report", "Submitted ticket classified")

        analytics_payload = request_json(base_url, "/analytics")
        assert_true(analytics_payload["total_tickets"] >= 1, "/analytics endpoint responds")

        history_payload = request_json(base_url, "/history?page=1&page_size=5")
        assert_true(history_payload["total"] >= 1, "/history endpoint responds")

        from backend.database import analytics_summary, init_db, list_tickets

        init_db()
        direct_summary = analytics_summary()
        assert_true(direct_summary["total_tickets"] >= 1, "Database analytics operation works")
        direct_history = list_tickets(page=1, page_size=5)
        assert_true(len(direct_history["items"]) >= 1, "Database history operation works")

        print("\nAll tests passed!")
        return 0
    except Exception as exc:
        print_fail(str(exc))
        return 1
    finally:
        stop_server(server)
        reset_database()


if __name__ == "__main__":
    sys.exit(main())
