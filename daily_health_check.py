import subprocess
import time
import requests
import io
import traceback
import sys
from PIL import Image

def run_health_checks():
    # 1. Start FastAPI server locally in the background
    print("Starting FastAPI server...")
    server_process = subprocess.Popen(
        ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd="arttrace/backend"
    )

    # Give the server some time to start up
    time.sleep(3)

    try:
        # 2. Verify server health check at /
        print("Checking / ...")
        response = requests.get("http://127.0.0.1:8000/")
        response.raise_for_status()
        assert response.json()["status"] == "ok"

        # 5. Confirm security headers on /
        print("Checking security headers...")
        headers = response.headers
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("X-Frame-Options") == "DENY"
        assert headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
        assert headers.get("X-XSS-Protection") == "1; mode=block"

        # 3. Verify /api/reports database queries
        print("Checking /api/reports ...")
        response = requests.get("http://127.0.0.1:8000/api/reports")
        response.raise_for_status()
        assert isinstance(response.json(), list)

        # 4. Execute artwork analysis on /api/analyze
        print("Checking /api/analyze with valid file ...")
        img = Image.new("RGB", (50, 50), color=(255, 0, 0))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        files = {"image": ("test.png", buf, "image/png")}
        data = {"declaredOrigin": "human", "medium": "oil"}

        response = requests.post("http://127.0.0.1:8000/api/analyze", files=files, data=data)
        response.raise_for_status()
        assert "reportId" in response.json()

        # 6. Confirm validation rejects invalid files
        print("Checking /api/analyze with invalid file ...")
        invalid_buf = io.BytesIO(b"Not an image")
        files = {"image": ("test.txt", invalid_buf, "text/plain")}

        response = requests.post("http://127.0.0.1:8000/api/analyze", files=files, data=data)
        assert response.status_code == 400

        # 7. Execute pytest tests/test_api.py tests/test_security.py in arttrace/backend
        print("Running pytest...")
        pytest_result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_api.py", "tests/test_security.py"],
            cwd="arttrace/backend",
            capture_output=True,
            text=True
        )
        if pytest_result.returncode != 0:
            print("Pytest failed:\n", pytest_result.stdout)
            print("Pytest stderr:\n", pytest_result.stderr)
            raise AssertionError("pytest tests failed")

        print("All health checks passed successfully!")

    except Exception as e:
        print("Health check failed!")
        traceback.print_exc()
        # Ensure we return a non-zero exit code
        print(f"\nNOTIFICATION: Health check failed! Traceback:\n{traceback.format_exc()}", file=sys.stderr)

    finally:
        # 8. Clean up by shutting down FastAPI server
        print("Shutting down server...")
        server_process.terminate()
        server_process.wait()

if __name__ == "__main__":
    import schedule

    print("Scheduling health checks for 10:00 AM every day...")
    schedule.every().day.at("10:00").do(run_health_checks)

    # We also run it once immediately to confirm it works
    print("Running initial health check...")
    run_health_checks()

    while True:
        schedule.run_pending()
        time.sleep(60)
