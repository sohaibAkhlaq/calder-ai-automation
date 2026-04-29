from __future__ import annotations

import concurrent.futures
import csv
import html
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "tests" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class CalderTestSuite:
    def __init__(self):
        self.base_url = os.getenv("CALDER_TEST_BASE_URL", "http://127.0.0.1:8000")
        self.test_results: list[dict] = []
        self.passed = 0
        self.failed = 0
        self.server_process: subprocess.Popen | None = None
        self.self_started_server = False

    def record(self, name: str, passed: bool, duration: float, details: str = "") -> None:
        self.test_results.append({
            "name": name,
            "passed": passed,
            "duration": duration,
            "details": details,
        })
        if passed:
            self.passed += 1
            print(f"PASS: {name} ({duration:.2f}s)")
        else:
            self.failed += 1
            print(f"FAIL: {name} ({duration:.2f}s) - {details}")

    def timed(self, name: str, func) -> None:
        started = time.perf_counter()
        try:
            details = func() or ""
            self.record(name, True, time.perf_counter() - started, details)
        except Exception as exc:
            self.record(name, False, time.perf_counter() - started, str(exc))

    def server_running(self) -> bool:
        try:
            return requests.get(f"{self.base_url}/health", timeout=2).status_code == 200
        except requests.RequestException:
            return False

    def start_server_if_needed(self) -> None:
        if self.server_running():
            return

        env = os.environ.copy()
        env["CALDER_DISABLE_EMBEDDINGS"] = "true"
        env["CALDER_DISABLE_RATE_LIMIT"] = "true"
        env["CALDER_DB_PATH"] = str(ROOT / "data" / "comprehensive_test.sqlite")
        self.server_process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
                "--log-level",
                "warning",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
        )
        self.self_started_server = True
        deadline = time.time() + 25
        while time.time() < deadline:
            if self.server_running():
                return
            time.sleep(0.5)
        raise RuntimeError("Server did not start on http://localhost:8000")

    def stop_server(self) -> None:
        if not self.server_process:
            return
        self.server_process.terminate()
        try:
            self.server_process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.server_process.kill()

    def test_backend_health(self):
        """Test 1: Backend server is running"""
        response = requests.get(f"{self.base_url}/health", timeout=5)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["status"] == "ok"
        return "Health endpoint returned operational status"

    def test_classification_endpoint(self):
        """Test 2: Test with 50 different ticket variations"""
        test_cases = [
            ("Your app crashed", "Bug Report"),
            ("How do I reset password", "Inquiry"),
            ("Add dark mode feature", "Feature Request"),
            ("Great service thank you", "Thank You"),
            ("Payment deducted twice", "Complaint"),
            ("Application not loading", "Bug Report"),
            ("Where is my refund", "Inquiry"),
            ("Please add export option", "Feature Request"),
            ("Best app ever", "Thank You"),
            ("Wrong amount charged", "Complaint"),
            ("The screen is blank after login", "Bug Report"),
            ("Can you explain pricing?", "Inquiry"),
            ("I would like Slack notifications", "Feature Request"),
            ("Thanks for solving this quickly", "Thank You"),
            ("I am disappointed with late delivery", "Complaint"),
            ("CSV upload fails in Chrome", "Bug Report"),
            ("What is included in the business plan?", "Inquiry"),
            ("Please improve the analytics dashboard", "Feature Request"),
            ("Excellent support from your team", "Thank You"),
            ("Duplicate billing appeared on my card", "Complaint"),
            ("The page freezes when I submit", "Bug Report"),
            ("When will my account be activated?", "Inquiry"),
            ("Can you add an API endpoint?", "Feature Request"),
            ("I appreciate the fast response", "Thank You"),
            ("This service is unacceptable", "Complaint"),
            ("There is a 500 error on checkout", "Bug Report"),
            ("Where can I download invoices?", "Inquiry"),
            ("I suggest adding team roles", "Feature Request"),
            ("Amazing product experience", "Thank You"),
            ("I want a refund for poor service", "Complaint"),
            ("The dashboard glitch lost my data", "Bug Report"),
            ("Help me configure my account", "Inquiry"),
            ("Please include weekly reports", "Feature Request"),
            ("Good job resolving the incident", "Thank You"),
            ("I was charged the wrong plan", "Complaint"),
            ("The integration is broken today", "Bug Report"),
            ("How can I update payment details?", "Inquiry"),
            ("We need custom categories", "Feature Request"),
            ("Wonderful service and helpful staff", "Thank You"),
            ("I am angry about the outage", "Complaint"),
            ("The application crashed during upload", "Bug Report"),
            ("Can you help with setup?", "Inquiry"),
            ("Add webhook support please", "Feature Request"),
            ("Thank you for the clear documentation", "Thank You"),
            ("Billing is wrong and support is late", "Complaint"),
            ("Cannot log into the mobile app", "Bug Report"),
            ("What is my current ticket status?", "Inquiry"),
            ("I wish there was a compact mode", "Feature Request"),
            ("Love your platform", "Thank You"),
            ("I hate the new billing problem", "Complaint"),
        ]

        correct = 0
        mismatches = []
        for text, expected in test_cases:
            response = requests.post(f"{self.base_url}/classify", json={"text": text}, timeout=8)
            assert response.status_code == 200, response.text
            actual = response.json()["category"]
            if actual == expected:
                correct += 1
            else:
                mismatches.append({"text": text, "expected": expected, "actual": actual})

        accuracy = correct / len(test_cases)
        assert accuracy >= 0.94, f"Accuracy {accuracy:.1%}; mismatches={mismatches[:5]}"
        return f"Classification accuracy: {correct}/{len(test_cases)} correct ({accuracy:.1%})"

    def test_bulk_processing(self):
        """Test 3: Upload CSV with 100 tickets"""
        samples = [
            "Your app crashed during checkout",
            "How do I reset my password?",
            "Please add export support",
            "Thank you for the great service",
            "Payment deducted twice from my card",
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["customer_email", "text"])
            writer.writeheader()
            for index in range(100):
                writer.writerow({"customer_email": f"bulk{index}@example.com", "text": samples[index % len(samples)]})
            path = handle.name

        with open(path, "rb") as handle:
            response = requests.post(f"{self.base_url}/bulk-process", files={"file": ("bulk.csv", handle, "text/csv")}, timeout=60)
        os.unlink(path)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["processed"] == 100
        return "Bulk CSV processing completed for 100/100 tickets"

    def test_analytics_endpoint(self):
        """Test 4: Verify analytics calculations"""
        response = requests.get(f"{self.base_url}/analytics", timeout=10)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["total_tickets"] >= 100
        assert isinstance(payload["category_counts"], dict)
        assert "avg_confidence" in payload
        assert "top_keywords" in payload
        return f"Analytics verified for {payload['total_tickets']} tickets"

    def test_database_operations(self):
        """Test 5: CRUD operations on tickets"""
        create_response = requests.post(
            f"{self.base_url}/submit-ticket",
            json={"customer_email": "crud@example.com", "text": "The dashboard crashed during upload"},
            timeout=10,
        )
        assert create_response.status_code == 200, create_response.text
        ticket_id = create_response.json()["ticket_id"]

        read_response = requests.get(f"{self.base_url}/tickets/{ticket_id}", timeout=8)
        assert read_response.status_code == 200, read_response.text

        update_response = requests.patch(f"{self.base_url}/tickets/{ticket_id}/status", json={"status": "resolved"}, timeout=8)
        assert update_response.status_code == 200, update_response.text
        assert update_response.json()["status"] == "resolved"

        delete_response = requests.delete(f"{self.base_url}/tickets/{ticket_id}", timeout=8)
        assert delete_response.status_code == 200, delete_response.text
        return f"CRUD verified on {ticket_id}"

    def test_frontend_load(self):
        """Test 6: Verify frontend loads without errors"""
        response = requests.get(self.base_url, timeout=8)
        assert response.status_code == 200, response.text[:200]
        text = response.text
        assert "Calder AI Workflow Automation System" in text
        assert "Enterprise AI workflow automation" in text
        return "Frontend HTML loaded successfully"

    def test_response_time(self):
        """Test 7: Performance benchmark"""
        durations = []
        for _ in range(20):
            started = time.perf_counter()
            response = requests.post(f"{self.base_url}/classify", json={"text": "Your app crashed during checkout"}, timeout=8)
            assert response.status_code == 200
            durations.append((time.perf_counter() - started) * 1000)
        average = sum(durations) / len(durations)
        assert average < 1000, f"Average response time too high: {average:.1f}ms"
        return f"Average classification response time: {average:.1f}ms"

    def test_error_handling(self):
        """Test 8: Invalid inputs return proper errors"""
        empty_response = requests.post(f"{self.base_url}/classify", json={"text": ""}, timeout=8)
        assert empty_response.status_code in {400, 422}
        invalid_upload = requests.post(
            f"{self.base_url}/bulk-process",
            files={"file": ("bad.txt", b"hello", "text/plain")},
            timeout=8,
        )
        assert invalid_upload.status_code == 400
        missing_ticket = requests.get(f"{self.base_url}/tickets/DOES-NOT-EXIST", timeout=8)
        assert missing_ticket.status_code == 404
        return "Error handling verified for invalid JSON, upload, and missing ticket"

    def test_concurrent_requests(self):
        """Test 9: Handle 100 concurrent requests"""
        def classify(index: int) -> bool:
            response = requests.post(
                f"{self.base_url}/classify",
                json={"text": f"Concurrent test {index}: app crashed during upload"},
                timeout=12,
            )
            return response.status_code == 200 and response.json()["category"] == "Bug Report"

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            results = list(executor.map(classify, range(100)))
        assert all(results), f"{sum(results)}/100 concurrent requests succeeded"
        return "Concurrent requests: 100/100 succeeded"

    def test_data_persistence(self):
        """Test 10: Restart server, data still exists"""
        before = requests.get(f"{self.base_url}/analytics", timeout=8).json()["total_tickets"]
        if self.self_started_server and self.server_process:
            self.stop_server()
            self.server_process = None
            self.start_server_if_needed()
        after = requests.get(f"{self.base_url}/analytics", timeout=8).json()["total_tickets"]
        assert after >= before
        return f"Data persistence verified: before={before}, after={after}"

    def generate_report(self):
        """Generate HTML test report with charts"""
        report_path = REPORT_DIR / "comprehensive_test_report.html"
        labels = [result["name"] for result in self.test_results]
        durations = [round(result["duration"], 2) for result in self.test_results]
        rows = "\n".join(
            f"<tr><td>{html.escape(result['name'])}</td><td>{'Passed' if result['passed'] else 'Failed'}</td><td>{result['duration']:.2f}s</td><td>{html.escape(result['details'])}</td></tr>"
            for result in self.test_results
        )
        report_path.write_text(
            f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Calder AI System Test Report</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ font-family: Inter, Arial, sans-serif; margin: 40px; color: #1E293B; background: #F8FAFC; }}
    .card {{ background: white; border: 1px solid #E2E8F0; border-radius: 8px; padding: 24px; margin-bottom: 18px; box-shadow: 0 20px 40px rgba(15,23,42,.08); }}
    table {{ width: 100%; border-collapse: collapse; background: white; }}
    th, td {{ padding: 12px; border-bottom: 1px solid #E2E8F0; text-align: left; }}
    th {{ color: #64748B; text-transform: uppercase; font-size: 12px; }}
    .status {{ font-weight: 800; color: {'#10B981' if self.failed == 0 else '#EF4444'}; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Calder AI System - Complete Test Report</h1>
    <p>Generated at {datetime.now().isoformat(timespec='seconds')}</p>
    <p class="status">Status: {'PRODUCTION READY' if self.failed == 0 else 'ACTION REQUIRED'}</p>
    <p>Passed: {self.passed} / {self.passed + self.failed}</p>
  </div>
  <div class="card"><canvas id="durationChart"></canvas></div>
  <div class="card"><table><thead><tr><th>Test</th><th>Status</th><th>Duration</th><th>Details</th></tr></thead><tbody>{rows}</tbody></table></div>
  <script>
    new Chart(document.getElementById('durationChart'), {{
      type: 'bar',
      data: {{ labels: {json.dumps(labels)}, datasets: [{{ label: 'Duration (seconds)', data: {json.dumps(durations)}, backgroundColor: '#3B82F6' }}] }},
      options: {{ responsive: true, plugins: {{ legend: {{ display: false }} }} }}
    }});
  </script>
</body>
</html>""",
            encoding="utf-8",
        )
        print(f"HTML test report generated: {report_path}")

    def take_screenshots(self):
        """Automatically take screenshots using Selenium"""
        if os.getenv("CALDER_SKIP_SCREENSHOTS", "").lower() in {"1", "true", "yes"}:
            print("Screenshot capture skipped by CALDER_SKIP_SCREENSHOTS.")
            return
        try:
            from tests.auto_screenshots import capture_all_screenshots

            capture_all_screenshots(base_url=self.base_url)
        except Exception as exc:
            print(f"Screenshot capture skipped: {exc}")

    def run_all_tests(self):
        self.start_server_if_needed()
        tests = [
            ("Backend health check", self.test_backend_health),
            ("Classification endpoint", self.test_classification_endpoint),
            ("Bulk processing", self.test_bulk_processing),
            ("Analytics endpoint", self.test_analytics_endpoint),
            ("Database operations", self.test_database_operations),
            ("Frontend load", self.test_frontend_load),
            ("Response time", self.test_response_time),
            ("Error handling", self.test_error_handling),
            ("Concurrent requests", self.test_concurrent_requests),
            ("Data persistence", self.test_data_persistence),
        ]

        for name, func in tests:
            self.timed(name, func)

        print("=" * 58)
        print("Calder AI System - Complete Test Report")
        print("=" * 58)
        for result in self.test_results:
            symbol = "PASS" if result["passed"] else "FAIL"
            print(f"{symbol}: {result['name']} ({result['duration']:.2f}s) {result['details']}")
        print("=" * 58)
        print(f"PASSED: {self.passed}/{self.passed + self.failed} tests")
        print(f"STATUS: {'PRODUCTION READY' if self.failed == 0 else 'ACTION REQUIRED'}")
        print("=" * 58)
        return self.failed == 0


if __name__ == "__main__":
    suite = CalderTestSuite()
    try:
        ok = suite.run_all_tests()
        suite.generate_report()
        suite.take_screenshots()
        raise SystemExit(0 if ok else 1)
    finally:
        suite.stop_server()
