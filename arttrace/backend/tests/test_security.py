"""Security, privacy and data-safety tests: owner tokens, upload checks, soft delete."""

import io
import os

from PIL import Image
from PIL.ExifTags import Base as ExifBase

from tests.conftest import art_image

ADMIN = {"X-Admin-Key": "test-admin-key"}


def _png(size=(64, 64)) -> io.BytesIO:
    img = Image.new("RGB", size)
    img.putdata([((x * 7) % 256, (x * 3) % 256, (x * 5) % 256) for x in range(size[0] * size[1])])
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _upload(client, name="art.png", data=None, mime="image/png"):
    return client.post(
        "/api/analyze",
        files={"image": (name, data if data is not None else _png(), mime)},
        data={"declaredOrigin": "human", "medium": "oil"},
    )


def _stored_path(upload_dir, created):
    """Where the report's image file is on disk (read from the database)."""
    from app.database import get_db
    from app.main import app
    from app.models import Report

    db = next(app.dependency_overrides[get_db]())
    try:
        path = db.get(Report, created["reportId"]).image_path
    finally:
        db.close()
    assert os.path.dirname(path) == os.path.abspath(upload_dir)
    return path


def test_owner_token_required_to_view_and_delete(client):
    created = _upload(client).json()
    rid, token = created["reportId"], created["ownerToken"]
    assert token

    assert client.get(f"/api/reports/{rid}").status_code == 404
    assert client.get(f"/api/reports/{rid}", headers={"X-Owner-Token": "wrong"}).status_code == 404
    assert client.delete(f"/api/reports/{rid}").status_code == 404

    owner = {"X-Owner-Token": token}
    fetched = client.get(f"/api/reports/{rid}", headers=owner)
    assert fetched.status_code == 200
    assert fetched.json()["ownerToken"] is None  # token is only ever shown once


def test_list_requires_admin_key(client):
    _upload(client)
    assert client.get("/api/reports").status_code == 403
    assert client.get("/api/reports", headers={"X-Admin-Key": "nope"}).status_code == 403
    assert len(client.get("/api/reports", headers=ADMIN).json()) == 1


def test_list_disabled_without_admin_key_configured(client, monkeypatch):
    monkeypatch.setattr("app.config.settings.admin_api_key", "")
    assert client.get("/api/reports", headers={"X-Admin-Key": ""}).status_code == 403


def test_exif_and_gps_stripped(client, test_upload_dir):
    exif = Image.Exif()
    exif[ExifBase.Artist] = "Jane Doe"
    exif[ExifBase.Make] = "SECRET-PHONE"
    exif[ExifBase.GPSInfo] = {2: (51.0, 30.0, 0.0)}
    buf = io.BytesIO()
    art_image((64, 64)).save(buf, format="JPEG", exif=exif, comment=b"SECRET-COMMENT")
    buf.seek(0)

    created = _upload(client, "photo.jpg", buf, "image/jpeg").json()
    with open(_stored_path(test_upload_dir, created), "rb") as f:
        raw = f.read()
    assert b"Jane Doe" not in raw and b"SECRET-PHONE" not in raw and b"SECRET-COMMENT" not in raw
    with Image.open(io.BytesIO(raw)) as stored:
        assert not stored.getexif()


def test_exif_rotation_kept_upright(client, test_upload_dir):
    exif = Image.Exif()
    exif[ExifBase.Orientation] = 6  # rotate 90 degrees on display
    buf = io.BytesIO()
    art_image((160, 80)).save(buf, format="JPEG", exif=exif)
    buf.seek(0)
    created = _upload(client, "photo.jpg", buf, "image/jpeg").json()
    with Image.open(_stored_path(test_upload_dir, created)) as stored:
        assert stored.size == (80, 160)


def test_rejects_non_image_with_image_name(client, test_upload_dir):
    r = _upload(client, "evil.png", io.BytesIO(b"<html><script>alert(1)</script></html>"))
    assert r.status_code == 400
    assert os.listdir(test_upload_dir) == []


def test_rejects_too_many_pixels(client, monkeypatch, test_upload_dir):
    monkeypatch.setattr("app.config.settings.max_image_pixels", 1000)
    r = _upload(client, data=_png((64, 64)))
    assert r.status_code == 400
    assert "pixels" in r.json()["detail"]
    assert os.listdir(test_upload_dir) == []


def test_failed_analysis_saves_nothing(client, monkeypatch, test_upload_dir):
    from analysis_engine.analyzer import AnalysisError

    def fail(**_):
        raise AnalysisError("boom")

    monkeypatch.setattr("app.services.analysis_service.analyze_artwork", fail)
    assert _upload(client).status_code == 422
    assert os.listdir(test_upload_dir) == []
    assert client.get("/api/reports", headers=ADMIN).json() == []


def test_rate_limit(client, monkeypatch):
    from app import security

    security._hits.clear()
    monkeypatch.setattr("app.config.settings.rate_limit_per_minute", 2)
    assert _upload(client).status_code == 200
    assert _upload(client).status_code == 200
    assert _upload(client).status_code == 429
    security._hits.clear()


def test_delete_is_restorable(client, test_upload_dir):
    created = _upload(client).json()
    rid, owner = created["reportId"], {"X-Owner-Token": created["ownerToken"]}
    path = _stored_path(test_upload_dir, created)

    assert client.delete(f"/api/reports/{rid}", headers=owner).status_code == 200
    assert client.get(f"/api/reports/{rid}", headers=owner).status_code == 404
    assert not os.path.exists(path)  # no longer publicly served

    restored = client.post(f"/api/reports/{rid}/restore", headers=owner)
    assert restored.status_code == 200
    assert os.path.exists(path)
    assert client.get(f"/api/reports/{rid}", headers=owner).status_code == 200


def test_restore_needs_owner(client):
    created = _upload(client).json()
    rid = created["reportId"]
    client.delete(f"/api/reports/{rid}", headers={"X-Owner-Token": created["ownerToken"]})
    assert client.post(f"/api/reports/{rid}/restore").status_code == 404


def test_purge_after_retention(client, monkeypatch, test_upload_dir):
    created = _upload(client).json()
    rid, owner = created["reportId"], {"X-Owner-Token": created["ownerToken"]}
    client.delete(f"/api/reports/{rid}", headers=owner)

    from app.config import settings

    trash_file = os.path.join(settings.trash_dir, os.path.basename(_stored_path(test_upload_dir, created)))
    assert os.path.exists(trash_file)

    monkeypatch.setattr("app.config.settings.delete_retention_days", -1)
    other = _upload(client).json()
    client.delete(f"/api/reports/{other['reportId']}", headers={"X-Owner-Token": other["ownerToken"]})
    assert not os.path.exists(trash_file)
    assert client.post(f"/api/reports/{rid}/restore", headers=owner).status_code == 404


def test_cors_does_not_reflect_any_origin_with_credentials(client):
    r = client.get("/", headers={"Origin": "https://evil.example", "Cookie": "a=b"})
    assert r.headers.get("access-control-allow-credentials") != "true"
    assert r.headers.get("access-control-allow-origin") in (None, "*")


def test_cors_closed_by_default():
    """With no CORS_ORIGINS set, only local dev servers may call the API from a browser."""
    from app.config import Settings

    origins = Settings(_env_file=None).cors_origin_list
    assert "*" not in origins
    assert all(o.startswith("http://localhost:") for o in origins)


def test_nosniff_header(client):
    assert client.get("/").headers["x-content-type-options"] == "nosniff"
