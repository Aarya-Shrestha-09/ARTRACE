import schedule
import time
import requests
import subprocess
import sys
import os
import traceback
from PIL import Image

def run_health_checks():
    print("Running daily health checks...")
    try:
        # 1. Verify server health check at /
        print("Checking server health at /...")
        r = requests.get("http://localhost:8000/")
        r.raise_for_status()

        # 2. Verify /api/reports database queries
        print("Checking /api/reports...")
        r = requests.get("http://localhost:8000/api/reports")
        r.raise_for_status()

        # 3. Execute artwork analysis test on /api/analyze
        print("Checking /api/analyze...")
        # Create a dummy image
        img = Image.new('RGB', (10, 10), color = 'white')
        img.save('test_image.jpg')
        with open("test_image.jpg", "rb") as f:
            files = {"image": ("test_image.jpg", f, "image/jpeg")}
            data = {"declaredOrigin": "human", "medium": "oil"}
            r = requests.post("http://localhost:8000/api/analyze", files=files, data=data)
        r.raise_for_status()
        os.remove("test_image.jpg")

        # 4. Confirm security headers
        print("Checking security headers...")
        r = requests.get("http://localhost:8000/")
        headers = r.headers
        assert "X-Content-Type-Options" in headers, "Missing X-Content-Type-Options"
        assert "X-Frame-Options" in headers, "Missing X-Frame-Options"

        # 5. Confirm validation rejects invalid files
        print("Checking invalid file rejection...")
        with open("daily_health_check.py", "rb") as f:
            files = {"image": ("test.py", f, "text/plain")}
            data = {"declaredOrigin": "human", "medium": "oil"}
            r = requests.post("http://localhost:8000/api/analyze", files=files, data=data)
        assert r.status_code == 400, f"Expected 400 for invalid file, got {r.status_code}"

        # 6. Execute pytest tests/test_api.py tests/test_security.py in arttrace/backend
        print("Running pytest...")
        subprocess.run(
            ["python3", "-m", "pytest", "tests/test_api.py", "tests/test_security.py"],
            cwd="arttrace/backend",
            env={**os.environ, "PYTHONPATH": os.path.abspath("arttrace/backend")},
            check=True
        )

        print("All health checks passed!")
    except Exception as e:
        print(f"Health check failed: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        # Notify immediately
        print("NOTIFYING IMMEDIATELY: Health check failed.")
        # Do not exit(1) so the schedule loop can continue running for the next day.

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-now", action="store_true")
    args = parser.parse_args()

    if args.run_now:
        run_health_checks()
    else:
        schedule.every().day.at("10:00").do(run_health_checks)
        while True:
            schedule.run_pending()
            time.sleep(60)

if __name__ == "__main__":
    main()
