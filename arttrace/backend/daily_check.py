import requests
import subprocess
import schedule
import time
import sys
import traceback
import io
from PIL import Image

BASE_URL = "http://localhost:8000"

def notify_user(message: str):
    # In a real app this would be an email/Slack, here we just print
    print(f"NOTIFICATION: {message}", file=sys.stderr)

def run_health_checks():
    try:
        # 1. Verify health check at /
        print("Checking / ...")
        resp = requests.get(f"{BASE_URL}/")
        resp.raise_for_status()

        # 2. Verify /api/reports database queries
        print("Checking /api/reports ...")
        resp = requests.get(f"{BASE_URL}/api/reports")
        resp.raise_for_status()

        # 3. Execute artwork analysis test on /api/analyze
        print("Checking /api/analyze with valid image ...")
        img = Image.new("RGB", (50, 50), color="blue")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        resp = requests.post(
            f"{BASE_URL}/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        resp.raise_for_status()

        # 4. Confirm security headers
        print("Checking security headers ...")
        resp = requests.get(f"{BASE_URL}/")
        resp.raise_for_status()
        headers = resp.headers
        assert headers.get("X-Content-Type-Options") == "nosniff", "Missing X-Content-Type-Options"
        assert headers.get("X-Frame-Options") == "DENY", "Missing X-Frame-Options"
        assert "max-age=" in headers.get("Strict-Transport-Security", ""), "Missing Strict-Transport-Security"

        # 5. Validation reject invalid files
        print("Checking invalid file rejection ...")
        img2 = Image.new("RGB", (10, 10), color="red")
        buf2 = io.BytesIO()
        img2.save(buf2, format="GIF")
        buf2.seek(0)
        resp = requests.post(
            f"{BASE_URL}/api/analyze",
            files={"image": ("bad.gif", buf2, "image/gif")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert resp.status_code == 400, f"Expected 400, got {resp.status_code}"

        # 6. Execute pytest tests/test_api.py tests/test_security.py
        print("Running pytest ...")
        # Ensure we run from the correct directory relative to this script
        import os
        base_dir = os.path.dirname(os.path.abspath(__file__))
        result = subprocess.run(
            ["python", "-m", "pytest", "tests/test_api.py", "tests/test_security.py"],
            capture_output=True,
            text=True,
            cwd=base_dir
        )
        if result.returncode != 0:
            raise Exception(f"Pytest failed:\n{result.stdout}\n{result.stderr}")

        print("All checks passed successfully!")

    except Exception as e:
        tb = traceback.format_exc()
        error_msg = f"Health check failed!\n{tb}"
        notify_user(error_msg)

if __name__ == "__main__":
    schedule.every().day.at("10:00").do(run_health_checks)

    print("Scheduled daily check at 10:00 AM. Press Ctrl+C to exit.")

    # Check once immediately for testing purposes
    # run_health_checks()

    while True:
        schedule.run_pending()
        time.sleep(60)
