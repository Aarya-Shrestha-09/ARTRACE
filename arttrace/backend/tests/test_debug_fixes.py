"""Regression tests for the December 2026 debugging pass. One test (or more) per fixed bug."""

import io
import os
import threading
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from PIL import Image

from analysis_engine import analyzer, metrics
from analysis_engine.analyzer import (
    AnalysisError,
    UnsuitableImageError,
    _compute_scores,
    _metric_agreement,
    analyze_artwork,
    normalize_image_mode,
)
from tests.conftest import art_bytes, art_image

FORM = {"declaredOrigin": "human", "medium": "oil"}


def _post(client, buf, name="art.png", mime="image/png", headers=None, form=FORM):
    return client.post(
        "/api/analyze", files={"image": (name, buf, mime)}, data=form, headers=headers or {}
    )


def _signup(client, email="sam@example.com"):
    r = client.post("/api/auth/register", json={"email": email, "password": "correct horse 1"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _files(d):
    return os.listdir(d) if os.path.isdir(d) else []


# --- 16-bit grayscale scans were read as almost all white ---------------------------


def _gray16(size=(200, 200)) -> Image.Image:
    x = np.linspace(0, 1, size[0])
    return Image.fromarray((np.outer(x, x) * 65535).astype(np.uint16))


def test_16bit_grayscale_keeps_its_tones():
    img = _gray16()
    assert img.mode.startswith("I")
    out = np.asarray(normalize_image_mode(img), dtype=np.float64)
    # A 0..1 outer-product ramp averages 0.25; Pillow's convert() clipped it to ~0.98
    assert 0.2 < out.mean() / 255 < 0.3


def test_16bit_scan_upload_is_not_white(client, test_upload_dir):
    buf = io.BytesIO()
    _gray16().save(buf, format="PNG")
    buf.seek(0)
    r = _post(client, buf, "scan.png")
    assert r.status_code == 200, r.text
    served = client.get(r.json()["imageUrl"], headers={"X-Owner-Token": r.json()["ownerToken"]})
    assert np.asarray(Image.open(io.BytesIO(served.content)).convert("L")).mean() < 128


# --- a damaged JPEG gave a 500 ------------------------------------------------------


def test_truncated_jpeg_is_a_400_and_saves_nothing(client, test_upload_dir):
    whole = art_bytes("JPEG", size=(300, 300)).getvalue()
    r = _post(client, io.BytesIO(whole[: len(whole) // 2]), "cut.jpg", "image/jpeg")
    assert r.status_code == 400
    assert "damaged or incomplete" in r.json()["detail"]
    assert _files(test_upload_dir) == []


# --- HEIC (iPhone) and MPO (many phone JPEGs) were rejected --------------------------


def test_heic_upload_accepted(client):
    r = _post(client, art_bytes("HEIF", size=(120, 120)), "IMG_0001.HEIC", "image/heic")
    assert r.status_code == 200, r.text


def test_phone_mpo_jpeg_accepted(client):
    img = art_image((120, 120))
    buf = io.BytesIO()
    img.save(buf, format="MPO", save_all=True, append_images=[img])
    buf.seek(0)
    assert Image.open(io.BytesIO(buf.getvalue())).format == "MPO"
    r = _post(client, buf, "photo.jpg", "image/jpeg")
    assert r.status_code == 200, r.text


# --- blank pages and pure noise got confident mid grades (~5.2) ----------------------


@pytest.mark.parametrize(
    "img, phrase",
    [
        (Image.new("RGB", (300, 300), "white"), "blank"),
        (Image.new("L", (300, 300), 0), "blank"),
        (Image.fromarray(np.random.default_rng(0).integers(0, 256, (300, 300, 3), dtype=np.uint8)),
         "random noise"),
        (art_image((40, 400)), "too small"),
    ],
    ids=["white", "black", "noise", "thin"],
)
def test_unmeasurable_images_are_refused_honestly(client, test_upload_dir, img, phrase):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    r = _post(client, buf)
    assert r.status_code == 422
    assert phrase in r.json()["detail"] and "No report was saved" in r.json()["detail"]
    assert _files(test_upload_dir) == []


@pytest.mark.parametrize(
    "img",
    [
        art_image((200, 200)),
        # A dithered gradient and a fine periodic print pattern are pictures, not noise
        Image.fromarray(
            ((np.outer(*[np.linspace(0, 1, 256)] * 2) > np.random.default_rng(1).random((256, 256)))
             * 255).astype(np.uint8)
        ),
        Image.fromarray(
            np.where(np.add.outer(np.arange(100), np.arange(100)) % 3 == 0, 10, 240).astype(np.uint8)
        ),
    ],
    ids=["art", "dithered", "periodic"],
)
def test_structured_images_are_still_graded(img):
    assert 1.0 <= analyze_artwork(img, "oil", "human")["breakdown"]["grade"] <= 10.0


# --- a failed metric was scored as a measured 0.0 ------------------------------------


def test_failed_metric_fails_the_analysis_instead_of_scoring_zero(monkeypatch):
    def broken(gray):
        raise RuntimeError("boom")

    monkeypatch.setattr(metrics, "compute_lacunarity", metrics._safe_metric(broken))
    with pytest.raises(AnalysisError):
        analyze_artwork(art_image((128, 128)), "oil", "human")


def test_non_finite_metric_is_an_error():
    nan_metric = metrics._safe_metric(lambda gray: float("nan"))
    with pytest.raises(metrics.MetricError):
        nan_metric(np.zeros((8, 8)))


def test_flat_spectrum_is_not_scored_as_natural():
    # Used to return -2.0, the "natural image" slope, which leaned human
    with pytest.raises(metrics.MetricError):
        metrics.compute_fourier_spectral_slope(np.full((64, 64), 0.5))


# --- signal strength rose when the metrics disagreed ---------------------------------


def test_agreement_is_share_of_metrics_on_the_winning_side():
    assert _metric_agreement([0.9, 0.8, 0.7], [1, 1, 1], 0.8) == 1.0
    assert _metric_agreement([0.9, 0.1, 0.5], [1, 1, 1], 0.6) == pytest.approx(1 / 3)
    assert _metric_agreement([0.9, 0.1], [1, 1], 0.5) == 0.0


def test_disagreeing_metrics_lower_signal_strength(monkeypatch):
    names = list(analyzer._METRIC_BOUNDS)
    agree = {n: 0.62 for n in names}
    split = {n: (1.0 if i % 2 else 0.4) for i, n in enumerate(names)}
    monkeypatch.setattr(analyzer, "_metric_human_signal", lambda n, v: v)
    monkeypatch.setattr(analyzer, "_min_max_normalize", lambda v, lo, hi: v)
    a, s = _compute_scores(agree, "oil", "human"), _compute_scores(split, "oil", "human")
    # The split image even leans further human overall, yet must not read as stronger
    assert s["humanConsistency"] >= a["humanConsistency"]
    assert a["confidence"] > s["confidence"]


# --- overclaiming wording ------------------------------------------------------------


def test_findings_do_not_overclaim():
    text = " ".join(analyze_artwork(art_image((200, 200)), "oil", "human")["explanation"]["keyFindings"])
    for phrase in ("hallmark", "genuine", "commonly observed in human", "typical of human"):
        assert phrase not in text


# --- uploads were public links; image URL came from the Host header -----------------


def test_uploaded_images_are_not_served_publicly(client, test_upload_dir):
    r = _post(client, art_bytes())
    assert r.status_code == 200
    (name,) = _files(test_upload_dir)
    assert client.get(f"/static/uploads/{name}").status_code == 404


def test_image_url_ignores_host_header(client):
    r = _post(client, art_bytes(), headers={"Host": "evil.example"})
    assert r.status_code == 200
    assert "evil" not in r.json()["imageUrl"]
    assert r.json()["imageUrl"].startswith("/api/reports/")


# --- signed-in uploads were left at a public link and not in the account -------------


def test_signed_in_upload_goes_straight_to_the_vault(client, test_upload_dir):
    from app.config import settings

    me = _signup(client)
    r = _post(client, art_bytes(), headers=me)
    assert r.status_code == 200, r.text
    body = r.json()
    rid = body["reportId"]
    assert body["ownerToken"] is None
    assert body["imageUrl"] == f"/api/vault/{rid}/image"
    assert _files(test_upload_dir) == []  # nothing in the public upload folder
    assert len(_files(settings.vault_dir)) == 1
    assert [p["reportId"] for p in client.get("/api/vault", headers=me).json()] == [rid]
    assert client.get(body["imageUrl"], headers=me).status_code == 200
    # The admin key can't open it, nor can another account
    assert client.get(f"/api/reports/{rid}", headers={"X-Admin-Key": "test-admin-key"}).status_code == 404
    assert client.get(body["imageUrl"], headers=_signup(client, "eve@example.com")).status_code == 404


# --- two parallel vault saves of one piece -------------------------------------------


@pytest.fixture
def file_db_client(client, tmp_path):
    """The client on a file SQLite database, like production (the shared in-memory
    test database fails parallel writes at once instead of waiting)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base, get_db
    from app.main import app

    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}",
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    make = sessionmaker(bind=engine)

    def override():
        db = make()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield client
    engine.dispose()


def test_parallel_vault_saves_only_one_wins(file_db_client):
    client = file_db_client
    r = _post(client, art_bytes())
    rid, owner = r.json()["reportId"], {"X-Owner-Token": r.json()["ownerToken"]}
    a, b = _signup(client, "a@example.com"), _signup(client, "b@example.com")
    results = []

    def save(h):
        try:
            results.append(client.post(f"/api/vault/{rid}", headers={**h, **owner}))
        except Exception as e:  # a server crash surfaces here in the test client
            results.append(e)

    threads = [threading.Thread(target=save, args=(h,)) for h in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not [x for x in results if isinstance(x, Exception)], results
    codes = sorted(x.status_code for x in results)
    assert codes[0] == 200 and codes[1] in (200, 404)
    owners = [h for h in (a, b) if client.get(f"/api/vault/{rid}", headers=h).status_code == 200]
    assert len(owners) == 1
    assert client.get(f"/api/vault/{rid}/image", headers=owners[0]).status_code == 200


# --- login rate limit locked out normal users ----------------------------------------


def test_successful_logins_are_not_rate_limited(client, monkeypatch):
    monkeypatch.setattr("app.config.settings.rate_limit_per_minute", 10)
    _signup(client)
    creds = {"email": "sam@example.com", "password": "correct horse 1"}
    for _ in range(15):
        assert client.post("/api/auth/login", json=creds).status_code == 200


def test_failed_logins_are_limited_per_account(client):
    _signup(client)
    _signup(client, "other@example.com")
    wrong = {"email": "sam@example.com", "password": "wrong password 1"}
    codes = [client.post("/api/auth/login", json=wrong).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    # Another account from the same network still signs in
    ok = {"email": "other@example.com", "password": "correct horse 1"}
    assert client.post("/api/auth/login", json=ok).status_code == 200


def test_rate_limit_table_forgets_idle_clients(monkeypatch):
    from app import security

    monkeypatch.setattr(security, "_MAX_KEYS", 100)
    monkeypatch.setattr(security, "_hits", security.defaultdict(security.deque))
    t = [1000.0]
    monkeypatch.setattr(security.time, "monotonic", lambda: t[0])
    for i in range(100):
        security.check_rate_limit(f"ip{i}", 5)
    t[0] += 120
    security.check_rate_limit("late", 5)
    security.check_rate_limit("late2", 5)
    assert len(security._hits) <= 3


# --- expired sessions piled up forever -----------------------------------------------


def test_expired_sessions_are_cleaned_up(client, test_db):
    from sqlalchemy.orm import Session

    from app.models import AuthSession

    _signup(client)
    with Session(test_db) as db:
        db.query(AuthSession).update({AuthSession.expires_at: datetime.now(UTC) - timedelta(days=1)})
        db.commit()
    client.post("/api/auth/login", json={"email": "sam@example.com", "password": "correct horse 1"})
    with Session(test_db) as db:
        assert db.query(AuthSession).count() == 1


# --- unbounded free-text fields ------------------------------------------------------


def test_style_and_subject_have_a_length_cap(client):
    r = _post(client, art_bytes(), form={**FORM, "style": "x" * 5000})
    assert r.status_code == 422


# --- large photos: stored as JPEG, analysis uses the decoded upload ------------------


def test_jpeg_upload_is_stored_as_jpeg_without_png_reencode(client, test_upload_dir):
    r = _post(client, art_bytes("JPEG", size=(400, 300)), "photo.jpg", "image/jpeg")
    assert r.status_code == 200
    (name,) = _files(test_upload_dir)
    assert name.endswith(".jpg")


def test_unsuitable_image_error_is_an_analysis_error():
    assert issubclass(UnsuitableImageError, AnalysisError)


# --- broken EXIF rejected a fine picture; times had no time zone ---------------------


def test_unreadable_exif_orientation_does_not_reject_the_image(client, monkeypatch):
    def broken(img, **kw):
        raise ValueError("bad EXIF")

    monkeypatch.setattr("app.utils.file_utils.ImageOps.exif_transpose", broken)
    assert _post(client, art_bytes("JPEG"), "p.jpg", "image/jpeg").status_code == 200


def test_created_at_carries_utc_offset(client):
    r = _post(client, art_bytes())
    created = r.json()["createdAt"]
    assert created.endswith("+00:00")
    again = client.get(f"/api/reports/{r.json()['reportId']}",
                       headers={"X-Owner-Token": r.json()["ownerToken"]}).json()["createdAt"]
    assert datetime.fromisoformat(again) == datetime.fromisoformat(created)


# --- waiting uploads could take every worker thread and freeze sign-in ---------------


def test_full_upload_queue_answers_busy_at_once(client, monkeypatch, test_upload_dir):
    monkeypatch.setattr("app.config.settings.max_queued_analyses", 0)
    r = _post(client, art_bytes())
    assert r.status_code == 503 and r.headers["retry-after"]
    assert _files(test_upload_dir) == []
