"""Upload size limit at the door, and API docs hidden by default."""

from app.main import _MAX_BODY


def test_declared_oversized_body_rejected_before_reading(client):
    r = client.post(
        "/api/analyze",
        content=b"x",
        headers={"Content-Length": str(_MAX_BODY + 1), "Content-Type": "multipart/form-data; boundary=b"},
    )
    assert r.status_code == 413


def test_chunked_oversized_body_rejected(client):
    def chunks():
        block = b"x" * (1024 * 1024)
        for _ in range(_MAX_BODY // len(block) + 2):
            yield block

    r = client.post(
        "/api/analyze",
        content=chunks(),
        headers={"Content-Type": "multipart/form-data; boundary=b"},
    )
    assert r.status_code == 413


def test_docs_hidden_by_default(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
