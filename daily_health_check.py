import io
import logging
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

import requests
import schedule
from PIL import Image

# Configure logging to output to console and file
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("daily_health_check.log"),
    ],
)
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:8000"


def notify_error(msg: str, tb: str):
    """Log the error and 'notify' the user."""
    logger.error("HEALTH CHECK FAILED:\n%s\nTraceback:\n%s", msg, tb)
    # Write specifically to stderr to ensure visibility as requested
    sys.stderr.write(f"\n[ALERT] HEALTH CHECK FAILED: {msg}\nTraceback:\n{tb}\n")


def create_test_image() -> io.BytesIO:
    """Create a simple test image in memory."""
    img = Image.new("RGB", (50, 50), color=(100, 100, 100))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def check_server_health():
    """Verify the server health check at /"""
    logger.info("Checking server health at /...")
    response = requests.get(f"{BASE_URL}/", timeout=5)
    response.raise_for_status()
    data = response.json()
    if data.get("status") != "ok":
        raise ValueError(f"Health check status is not 'ok': {data}")


def check_api_reports():
    """Verify /api/reports database queries."""
    logger.info("Checking /api/reports...")
    response = requests.get(f"{BASE_URL}/api/reports", timeout=5)
    response.raise_for_status()
    # It should return a list, even if empty
    data = response.json()
    if not isinstance(data, list):
        raise ValueError(f"Expected a list from /api/reports, got {type(data)}")


def check_api_analyze():
    """Execute an artwork analysis test on /api/analyze."""
    logger.info("Checking /api/analyze...")
    buf = create_test_image()

    files = {"image": ("test.png", buf, "image/png")}
    data = {"declaredOrigin": "human", "medium": "oil"}

    response = requests.post(
        f"{BASE_URL}/api/analyze",
        files=files,
        data=data,
        timeout=10,
    )
    response.raise_for_status()

    res_data = response.json()
    if "reportId" not in res_data:
        raise ValueError("Missing 'reportId' in analyze response")

    return res_data["reportId"]


def check_security_headers():
    """Confirm security headers are present."""
    logger.info("Checking security headers...")
    response = requests.get(f"{BASE_URL}/", timeout=5)
    headers = response.headers

    expected_headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "X-XSS-Protection": "1; mode=block",
    }

    for key, expected_value in expected_headers.items():
        actual_value = headers.get(key)
        if actual_value != expected_value:
            raise ValueError(f"Missing or incorrect header {key}. Expected: {expected_value}, Got: {actual_value}")


def check_invalid_file_rejection():
    """Confirm invalid files are rejected."""
    logger.info("Checking invalid file rejection...")
    # Using text/plain should be rejected
    files = {"image": ("test.txt", io.BytesIO(b"Not an image"), "text/plain")}
    data = {"declaredOrigin": "human", "medium": "oil"}

    response = requests.post(
        f"{BASE_URL}/api/analyze",
        files=files,
        data=data,
        timeout=5,
    )
    if response.status_code != 400:
        raise ValueError(f"Expected 400 Bad Request for invalid file, got {response.status_code}")


def execute_pytest():
    """Execute pytest tests/test_api.py tests/test_security.py in arttrace/backend."""
    logger.info("Executing pytest tests/test_api.py tests/test_security.py...")
    backend_dir = Path(__file__).parent / "arttrace" / "backend"

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_api.py", "tests/test_security.py"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(f"Pytest failed with exit code {result.returncode}\nStdout:\n{result.stdout}\nStderr:\n{result.stderr}")


def run_all_checks():
    """Run all health checks."""
    logger.info("=== Starting Daily Health Check ===")
    try:
        check_server_health()
        check_api_reports()
        check_api_analyze()
        check_security_headers()
        check_invalid_file_rejection()
        execute_pytest()
        logger.info("=== All health checks passed successfully! ===")
    except Exception as e:
        notify_error(str(e), traceback.format_exc())


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--run-now":
        # Allow running immediately for testing
        run_all_checks()
    else:
        logger.info("Scheduling daily health check at 10:00 AM.")
        schedule.every().day.at("10:00").do(run_all_checks)

        while True:
            schedule.run_pending()
            time.sleep(60)
