#!/usr/bin/env python3
import requests
import subprocess
import sys
import os
import time
import traceback

def notify_failure(error_msg, trace_msg):
    """
    Called when a failure occurs. This satisfies the requirement to "notify me immediately"
    and logs the exact traceback.
    In a real system, this could send an email, Slack message, etc.
    For this test environment, we print to stderr.
    """
    notification = f"""
========================================
🚨 ARTRACE HEALTH CHECK FAILED 🚨
========================================
Error: {error_msg}

Traceback:
{trace_msg}
========================================
    """
    print(notification, file=sys.stderr)

def main():
    print("Running daily health check on ARTRACE backend...")

    # Ensure run from the root of repo
    repo_root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(repo_root)

    backend_dir = os.path.join(repo_root, "arttrace", "backend")

    if not os.path.exists(backend_dir):
        msg = f"Error: Backend directory {backend_dir} not found."
        notify_failure(msg, "N/A")
        sys.exit(1)

    # 1. Start server
    print("Starting backend server for testing...")

    # Create the command and try to find the executable in the virtualenv if it exists
    python_exe = sys.executable
    venv_python = os.path.join(repo_root, "venv", "bin", "python")
    if os.path.exists(venv_python):
        python_exe = venv_python

    print(f"Using python executable: {python_exe}")

    server_process = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=backend_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Wait for the server to start, checking if it crashed
    for i in range(10):
        time.sleep(0.5)
        if server_process.poll() is not None:
            stdout, stderr = server_process.communicate()
            error_msg = "Server process crashed on startup!"
            trace_msg = f"STDOUT:\n{stdout.decode()}\nSTDERR:\n{stderr.decode()}"
            notify_failure(error_msg, trace_msg)
            sys.exit(1)

    time.sleep(2) # Additional wait to ensure it's fully up

    try:
        # 1. verify the server health check at /
        print("1. Verifying health check at /...")
        r = requests.get("http://localhost:8000/")
        if r.status_code != 200:
            raise Exception(f"Health check failed with status code {r.status_code}")
        print(f"   Health check OK: {r.json()}")

        # 2. verify /api/reports database queries
        print("2. Verifying /api/reports database queries...")
        r = requests.get("http://localhost:8000/api/reports")
        if r.status_code != 200:
            raise Exception(f"/api/reports check failed with status code {r.status_code}")
        print(f"   /api/reports check OK, returned {len(r.json())} reports")

        # 3. execute an artwork analysis test on /api/analyze
        print("3. Executing artwork analysis test on /api/analyze...")
        import PIL.Image
        import io
        img = PIL.Image.new("RGB", (50, 50), color=(100, 100, 100))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        files = {"image": ("test.png", buf.read(), "image/png")}
        data = {"declaredOrigin": "human", "medium": "oil"}

        r = requests.post("http://localhost:8000/api/analyze", files=files, data=data)
        if r.status_code != 200:
            raise Exception(f"/api/analyze check failed with status code {r.status_code}. Response: {r.text}")
        print("   /api/analyze check OK")

        # 4. confirm security headers and validation reject invalid files
        print("4. Confirming security headers and validation reject invalid files...")
        files = {"image": ("test.txt", b"this is a text file", "text/plain")}
        r = requests.post("http://localhost:8000/api/analyze", files=files, data=data)
        if r.status_code == 200:
            raise Exception("Security validation failed! Invalid file was accepted.")
        print(f"   Invalid file validation OK (rejected with {r.status_code})")

        # Check security headers on root
        r = requests.get("http://localhost:8000/")
        headers = r.headers
        print(f"   Headers returned: {list(headers.keys())}")

        if "X-Content-Type-Options" not in headers:
            raise Exception("Security header X-Content-Type-Options is missing!")

        print("   Security headers confirmed.")

        # 5. execute pytest tests/test_api.py tests/test_security.py in arttrace/backend
        print("5. Executing pytest tests/test_api.py tests/test_security.py in arttrace/backend...")
        env = os.environ.copy()

        test_files = ["tests/test_api.py", "tests/test_security.py"]

        result = subprocess.run(
            [python_exe, "-m", "pytest"] + test_files,
            capture_output=True,
            text=True,
            cwd=backend_dir,
            env=env
        )
        if result.returncode != 0:
            raise Exception(f"Pytest execution failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

        print("   Pytest executed successfully!")

        print("\nAll health checks completed successfully!")
    except Exception as e:
        trace_msg = traceback.format_exc()
        notify_failure(str(e), trace_msg)
        sys.exit(1)
    finally:
        server_process.terminate()
        server_process.wait()

if __name__ == "__main__":
    main()
