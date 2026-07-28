import schedule
import time
import requests
import subprocess
import traceback
import sys
import os

API_BASE_URL = "http://localhost:8000"

def run_health_check():
    print("Starting daily health check...")
    try:
        # 1. Verify health check at /
        print("Checking / ...")
        resp = requests.get(f"{API_BASE_URL}/")
        resp.raise_for_status()

        # Verify Security Headers on /
        headers = resp.headers
        assert headers.get("X-Content-Type-Options") == "nosniff", "Missing X-Content-Type-Options"
        assert headers.get("X-Frame-Options") == "DENY", "Missing X-Frame-Options"
        assert headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains", "Missing Strict-Transport-Security"
        assert headers.get("X-XSS-Protection") == "1; mode=block", "Missing X-XSS-Protection"

        # 2. Verify /api/reports database queries
        print("Checking /api/reports ...")
        resp = requests.get(f"{API_BASE_URL}/api/reports")
        resp.raise_for_status()

        # 3. Execute artwork analysis test on /api/analyze
        print("Checking /api/analyze with dummy image ...")
        # Create a dummy image
        os.makedirs("temp", exist_ok=True)
        dummy_image_path = "temp/dummy.jpg"
        from PIL import Image
        img = Image.new('RGB', (10, 10), color = 'red')
        img.save(dummy_image_path)

        with open(dummy_image_path, "rb") as f:
            files = {"image": ("dummy.jpg", f, "image/jpeg")}
            data = {"declaredOrigin": "human", "medium": "oil"}
            resp = requests.post(f"{API_BASE_URL}/api/analyze", files=files, data=data)
            resp.raise_for_status()

        # 4. Confirm validation reject invalid files
        print("Checking /api/analyze with invalid file ...")
        invalid_file_path = "temp/invalid.txt"
        with open(invalid_file_path, "w") as f:
            f.write("This is not an image.")

        with open(invalid_file_path, "rb") as f:
            files = {"image": ("invalid.txt", f, "text/plain")}
            data = {"declaredOrigin": "human", "medium": "oil"}
            resp = requests.post(f"{API_BASE_URL}/api/analyze", files=files, data=data)
            assert resp.status_code == 400, f"Expected 400, got {resp.status_code}"

        # 5. Execute pytest tests/test_api.py tests/test_security.py in arttrace/backend
        print("Running pytest ...")
        result = subprocess.run(
            ["python3", "-m", "pytest", "tests/test_api.py", "tests/test_security.py"],
            cwd="arttrace/backend",
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            raise Exception(f"Pytest failed:\n{result.stdout}\n{result.stderr}")

        print("Health check completed successfully.")

    except Exception as e:
        print("NOTIFY: Health check failed!", file=sys.stderr)
        traceback.print_exc()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--run-now":
        run_health_check()
    else:
        schedule.every().day.at("10:00").do(run_health_check)
        print("Scheduled daily health check at 10:00 AM.")
        while True:
            schedule.run_pending()
            time.sleep(60)
