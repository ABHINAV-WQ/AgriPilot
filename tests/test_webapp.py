"""Integration tests for the unified cross-platform Agripilot PWA & REST API."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import webapp.api as api_mod


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "webapp_test.db"
    monkeypatch.setenv("AGRIPILOT_DB_PATH", str(db_file))
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_FROM", raising=False)
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    monkeypatch.delenv("SMS_WEBHOOK_URL", raising=False)
    api_mod._db = None
    test_client = TestClient(api_mod.app)
    registered = test_client.post("/api/auth/register", json={
        "username": "test-owner",
        "full_name": "Test Owner",
        "email": "owner@example.test",
        "mobile": "+919876543210",
    })
    assert registered.status_code == 200
    requested = test_client.post("/api/auth/request-otp", json={
        "contact": "owner@example.test",
        "purpose": "login",
    })
    assert requested.status_code == 200
    verified = test_client.post("/api/auth/verify-otp", json={
        "contact": "owner@example.test",
        "purpose": "login",
        "otp": requested.json()["dev_otp"],
    })
    assert verified.status_code == 200
    return test_client


def test_pwa_shell_manifest_sw_and_icons(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Agripilot" in r.text
    assert "/manifest.webmanifest" in r.text

    m = client.get("/manifest.webmanifest")
    assert m.status_code == 200
    mj = m.json()
    assert mj["name"] == "Agripilot"
    assert mj["short_name"] == "Agripilot"
    assert mj["display"] == "standalone"
    assert len(mj["icons"]) >= 2

    sw = client.get("/sw.js")
    assert sw.status_code == 200
    assert "agripilot" in sw.text
    assert "/api/" in sw.text

    app_js = client.get("/static/app.js")
    assert app_js.status_code == 200
    assert "navigator.geolocation.getCurrentPosition" in app_js.text
    assert "Use Current Location" in app_js.text

    ico = client.get("/static/icons/icon-192.png")
    assert ico.status_code == 200 and ico.headers["content-type"].startswith("image/png")


def test_web_data_requires_a_verified_session(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("AGRIPILOT_DB_PATH", str(tmp_path / "anonymous.db"))
    api_mod._db = None
    anonymous = TestClient(api_mod.app)
    assert anonymous.get("/").status_code == 200
    response = anonymous.get("/api/farmers")
    assert response.status_code == 401
    assert response.json()["detail"] == "Sign in to access AgriPilot data."


def test_web_session_can_be_checked_and_revoked(client: TestClient) -> None:
    session = client.get("/api/auth/me")
    assert session.status_code == 200
    assert session.json()["account"]["email"] == "owner@example.test"
    cookie = client.cookies.get("agripilot_session")
    assert cookie

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert "httponly" in logout.headers["set-cookie"].lower()
    assert client.get("/api/farmers").status_code == 401


def test_production_registration_requires_server_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("AGRIPILOT_DB_PATH", str(tmp_path / "production.db"))
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("AGRIPILOT_REGISTRATION_KEY", raising=False)
    api_mod._db = None
    production_client = TestClient(api_mod.app)
    account = {
        "username": "owner",
        "full_name": "Owner",
        "email": "owner@example.test",
        "mobile": "+919876543210",
    }
    assert production_client.post("/api/auth/register", json=account).status_code == 503

    monkeypatch.setenv("AGRIPILOT_REGISTRATION_KEY", "private-setup-key")
    assert production_client.post(
        "/api/auth/register",
        json={**account, "registration_key": "wrong-key"},
    ).status_code == 403
    assert production_client.post(
        "/api/auth/register",
        json={**account, "registration_key": "private-setup-key"},
    ).status_code == 200


def test_demo_login_is_development_only(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("AGRIPILOT_DB_PATH", str(tmp_path / "demo.db"))
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AGRIPILOT_DEMO_MODE", "1")
    api_mod._db = None
    demo_client = TestClient(api_mod.app)

    status = demo_client.get("/api/auth/status").json()
    assert status["demo_mode"] is True
    response = demo_client.post("/api/auth/demo-login")
    assert response.status_code == 200
    assert response.json()["account"]["email"] == "demo@agripilot.local"
    assert demo_client.get("/api/dashboard").status_code == 200

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("AGRIPILOT_DEMO_MODE", raising=False)
    api_mod._db = None
    production_client = TestClient(api_mod.app)
    assert production_client.post("/api/auth/demo-login").status_code == 403


def test_health_languages_and_dashboard(client: TestClient) -> None:
    h = client.get("/api/health").json()
    assert h["app"] == "Agripilot"
    assert h["status"] == "ok"
    assert h["languages_count"] == 23

    langs = client.get("/api/languages").json()
    assert len(langs) == 23
    assert langs[0]["code"] == "en"

    brx = client.get("/api/translations/brx").json()
    assert len(brx) >= 60

    dash = client.get("/api/dashboard").json()
    assert "counts" in dash
    assert dash["models"]["cnn"]["trained"] is True
    assert len(client.get("/api/crops").json()) >= 10
    assert len(client.get("/api/diseases").json()) >= 10
    assert len(client.get("/api/history?limit=1").json()) <= 1


def test_authenticated_database_backup_download(client: TestClient) -> None:
    response = client.get("/api/backup")
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith(".db\"")
    assert response.content.startswith(b"SQLite format 3")


def test_cultivation_progress_is_saved_for_selected_farmer_and_land(client: TestClient) -> None:
    initial = client.get(
        "/api/cultivation/progress",
        params={"farmer_id": "FRM-DEMO-001", "land_id": "LND-DEMO-001", "crop_key": "rice"},
    )
    assert initial.status_code == 200
    assert initial.json() == {}

    saved = client.post("/api/cultivation/progress", json={
        "farmer_id": "FRM-DEMO-001",
        "land_id": "LND-DEMO-001",
        "crop_key": "rice",
        "stage_number": 1,
        "completed": True,
    })
    assert saved.status_code == 200
    progress = client.get(
        "/api/cultivation/progress",
        params={"farmer_id": "FRM-DEMO-001", "land_id": "LND-DEMO-001", "crop_key": "rice"},
    )
    assert progress.json() == {"1": True}

    wrong_land = client.post("/api/cultivation/progress", json={
        "farmer_id": "FRM-DEMO-002",
        "land_id": "LND-DEMO-001",
        "crop_key": "rice",
        "stage_number": 1,
        "completed": True,
    })
    assert wrong_land.status_code == 404


def test_farmer_land_soil_ocr_crop_fert_and_risk_flow(client: TestClient) -> None:
    fr = client.post("/api/farmers", json={
        "full_name": "Lakshmi Devi",
        "mobile_number": "+919876543211",
        "village": "Tenali",
        "district": "Guntur",
        "state": "Andhra Pradesh",
        "preferred_language": "te",
        "experience_years": 8,
    })
    assert fr.status_code == 200
    fid = fr.json()["farmer_id"]

    lr = client.post("/api/lands", json={
        "farmer_id": fid,
        "land_area": 2.5,
        "area_unit": "acre",
        "village_location": "Block A",
        "soil_type": "Clay Loam",
    })
    assert lr.status_code == 200
    lid = lr.json()["land_id"]
    assert abs(lr.json()["area_hectares"] - 1.0117) < 0.01

    sr = client.post("/api/soil-tests", json={
        "land_id": lid,
        "ph": 6.7, "ec": 0.8, "nitrogen": 230, "phosphorus": 16,
        "potassium": 195, "organic_carbon": 0.58,
    })
    assert sr.status_code == 200
    tid = sr.json()["test_id"]

    an = client.get(f"/api/soil-analysis/{tid}")
    assert an.status_code == 200
    assert an.json()["overall_status"] in ("Green", "Yellow", "Orange", "Red")

    suit = client.post("/api/suitability", json={"land_id": lid, "soil_test_id": tid, "season": "Kharif"})
    assert suit.status_code == 200 and len(suit.json()) >= 5
    other_land = client.post("/api/lands", json={
        "farmer_id": fid,
        "land_area": 1.0,
        "area_unit": "acre",
        "village_location": "Block B",
        "soil_type": "Loam",
    })
    assert other_land.status_code == 200
    mismatch = client.post("/api/suitability", json={
        "land_id": other_land.json()["land_id"],
        "soil_test_id": tid,
        "season": "Kharif",
    })
    assert mismatch.status_code == 404

    ocr = client.post(
        "/api/soil-ocr",
        files={"file": ("card.txt", b"pH: 6.8\nEC: 0.75\nNitrogen: 240\nPhosphorus: 18\nPotassium: 205\n", "text/plain")},
    )
    assert ocr.status_code == 200
    assert ocr.json()["ok"] is True
    assert ocr.json()["verified"] is False
    assert ocr.json()["values"]["ph"] == 6.8

    crop = client.post("/api/crop-recommend", json={
        "N": 90, "P": 42, "K": 43, "temperature": 24, "humidity": 82, "ph": 6.5, "rainfall": 210,
        "farmer_id": fid, "land_id": lid, "soil_test_id": tid,
    })
    assert crop.status_code == 200 and len(crop.json()["suggestions"]) == 3

    fert = client.post("/api/fertilizer", json={
        "crop_key": "chickpea", "soil_n": 600, "soil_p": 6, "soil_k": 150,
        "land_area": 1.0, "area_unit": "hectare", "farmer_id": fid, "land_id": lid,
    })
    assert fert.status_code == 200
    assert fert.json()["needs_review"] is True
    assert fert.json()["urea_kg_ha"] == 0.0

    risk = client.post("/api/disease-risk", json={
        "crop_key": "rice", "temperature": 26, "humidity": 88, "rainfall": 30,
        "growth_stage": "Vegetative", "previous_occurrence": True,
    })
    assert risk.status_code == 200
    assert risk.json()["risk_level"] in ("Low", "Medium", "High")
    assert "wetness_index" in risk.json()

    bot = client.post("/api/assistant", json={"question": "dashboard summary", "farmer_id": fid})
    assert bot.status_code == 200 and "farmer" in bot.json()["answer"].lower()


def test_disease_scan_endpoint_runs_real_cnn(client: TestClient) -> None:
    sample = ROOT / "assets" / "disease_images" / "sample_early_blight_leaf.png"
    with sample.open("rb") as fh:
        res = client.post(
            "/api/disease-scan",
            files={"file": (sample.name, fh, "image/png")},
            data={"crop_key": "tomato"},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["model_mode"] == "MobileNetV2 CNN (Trained)"
    assert len(body["top_predictions"]) == 3
    assert 0.0 < body["confidence_pct"] <= 100.0
