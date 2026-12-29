"""Release-readiness, model-verification, auth, i18n, OCR, and live API tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.db_manager import DatabaseManager
from ml.cnn_disease_model import CNN_LABELS_PATH, CNN_MODEL_PATH, PlantDiseaseCNN
from ml.disease_risk_model import compute_wetness_stress_index, train_disease_risk_model
from services.auth_service import AuthService
from services.languages import LANGUAGES
from services.soil_ocr import extract_soil_report_draft, ocr_capabilities, parse_soil_report_text
from services.soilgrids_service import fetch_soilgrids_reference
from services.weather_service import fetch_nasa_power_history, fetch_open_meteo_weather
from tools.validate_field_data import validate_csv


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    return DatabaseManager(db_path=tmp_path / "release_test.db")


def test_all_23_translation_files_have_full_key_coverage() -> None:
    trans_dir = ROOT / "translations"
    en = json.loads((trans_dir / "en.json").read_text(encoding="utf-8"))
    en_keys = set(en.keys())
    assert len(en_keys) >= 60

    for code in LANGUAGES:
        path = trans_dir / f"{code}.json"
        assert path.exists(), f"Missing translation file: {path.name}"
        bundle = json.loads(path.read_text(encoding="utf-8"))
        missing = en_keys - set(bundle.keys())
        assert not missing, f"{code}.json missing keys: {sorted(missing)}"
        empty = [k for k, v in bundle.items() if not str(v).strip()]
        assert not empty, f"{code}.json has empty values: {empty}"


def test_trained_cnn_loads_and_predicts_real_plantvillage_image() -> None:
    if not (CNN_MODEL_PATH.exists() and CNN_LABELS_PATH.exists()):
        pytest.skip("Trained CNN weights not present")

    cnn = PlantDiseaseCNN()
    assert cnn.is_cnn_ready is True
    labels = json.loads(CNN_LABELS_PATH.read_text(encoding="utf-8"))
    assert len(labels) == 38

    # Verify every PlantVillage class resolves cleanly without throwing
    db = DatabaseManager(db_path=ROOT / "database" / "agripilot.db")
    catalog = {d["class_label"]: d for d in db.get_all_diseases()}
    for lbl in labels:
        info = cnn._lookup_disease_info(lbl, catalog)
        assert info["disease_name_en"]
        assert info["is_healthy"] in (0, 1)

    pv_root = ROOT / "data" / "datasets" / "PlantVillage" / "raw" / "color" / "Tomato___Early_blight"
    sample_img = next(pv_root.glob("*.JPG"), None) or next(pv_root.glob("*.jpg"), None)
    assert sample_img is not None
    res = cnn.predict_leaf(str(sample_img), "tomato", catalog)
    assert res["model_mode"] == "MobileNetV2 CNN (Trained)"
    assert 0.0 < res["confidence_pct"] <= 100.0
    assert len(res["top_predictions"]) == 3
    assert sum(p["confidence_pct"] for p in res["top_predictions"]) <= 100.5


def test_crop_model_metrics_include_cv_and_honest_validation_scope() -> None:
    metrics_path = ROOT / "models" / "crop_model_metrics.json"
    m = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert m["is_regional_validated"] is False
    assert "cross_validation" in m and m["cross_validation"]["n_splits"] == 5
    assert "noise_robustness" in m and "sigma_10pct" in m["noise_robustness"]
    assert "feature_importances" in m and len(m["feature_importances"]) >= 7
    assert "NOT verified" in m["validation_scope"] or "NOT field validation" in m["validation_scope"]


def test_disease_risk_schema_validation_and_wetness_index(tmp_path: Path) -> None:
    bad_csv = tmp_path / "bad_risk.csv"
    pd.DataFrame([{"temperature": 25.0, "humidity": 80.0}]).to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="missing required columns"):
        train_disease_risk_model(bad_csv)

    bad_label_csv = tmp_path / "bad_label.csv"
    pd.DataFrame([{
        "temperature": 25.0, "humidity": 80.0, "rainfall": 10.0,
        "previous_occurrence": 0, "crop_key": "rice",
        "growth_stage": "Vegetative", "risk_level": "Extreme",
    }]).to_csv(bad_label_csv, index=False)
    with pytest.raises(ValueError, match="Invalid risk_level"):
        train_disease_risk_model(bad_label_csv)

    low = compute_wetness_stress_index(38.0, 40.0, 0.0)
    high = compute_wetness_stress_index(24.0, 90.0, 35.0)
    assert low["index_band"] == "Low"
    assert high["index_band"] == "High"


def test_auth_production_fails_closed_and_sms_provider(
    temp_db: DatabaseManager, monkeypatch: pytest.MonkeyPatch
) -> None:
    auth = AuthService(temp_db)
    ok, _, uid = auth.register("farmer1", "Ravi Kumar", "ravi@example.com", "+919876543210", "te")
    assert ok and uid is not None
    # Duplicate rejected
    ok_dup, _, _ = auth.register("farmer1", "Ravi Kumar", "ravi@example.com", "+919876543210", "te")
    assert ok_dup is False

    # Production mode without provider MUST fail closed and never return OTP
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_FROM", raising=False)
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    monkeypatch.delenv("SMS_WEBHOOK_URL", raising=False)

    ok_p, msg_p, leaked_otp = auth.issue_otp(uid, "email", "ravi@example.com", "login")
    assert ok_p is False
    assert leaked_otp is None
    assert "production mode" in msg_p.lower()

    # Development mode returns OTP and enforces 5-attempt lockout
    monkeypatch.setenv("APP_ENV", "development")
    ok_d, _, otp = auth.issue_otp(uid, "email", "ravi@example.com", "register")
    assert ok_d is True and otp is not None and len(otp) == 6
    for _ in range(5):
        v_ok, _, _ = auth.verify_otp("ravi@example.com", "register", "000000")
        assert v_ok is False
    v_lock, lock_msg, _ = auth.verify_otp("ravi@example.com", "register", otp)
    assert v_lock is False
    assert "no active otp" in lock_msg.lower() or "maximum" in lock_msg.lower()

    # Mocked Twilio SMS delivery succeeds in production
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC_test")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok_test")
    monkeypatch.setenv("TWILIO_FROM_NUMBER", "+15005550006")

    class FakeResp:
        status_code = 201

    monkeypatch.setattr("services.auth_service.requests.post", lambda *a, **kw: FakeResp())
    status = auth.delivery_status()
    assert status["sms_configured"] is True
    assert status["sms_provider"] == "twilio"
    ok_sms, _, sms_otp = auth.issue_otp(uid, "sms", "+919876543210", "login")
    assert ok_sms is True and sms_otp is None


def test_soil_ocr_parser_and_draft_fallback(tmp_path: Path) -> None:
    sample_text = """
    Soil Health Card — District Lab
    pH (1:2.5): 6.85
    EC (dS/m): 0.72
    Organic Carbon (%): 0.62
    Available Nitrogen (kg/ha): 245
    Available Phosphorus (kg/ha): 18.5
    Available Potassium (kg/ha): 210
    Sulphur: 12.4
    Zinc (ppm): 0.75
    Boron: 0.45
    Iron: 4.8
    """
    parsed = parse_soil_report_text(sample_text)
    assert parsed["ph"] == 6.85
    assert parsed["ec"] == 0.72
    assert parsed["nitrogen"] == 245.0
    assert parsed["phosphorus"] == 18.5
    assert parsed["potassium"] == 210.0
    assert parsed["organic_carbon"] == 0.62
    assert parsed["zinc"] == 0.75

    # Out-of-range values ignored
    bad = parse_soil_report_text("pH: 19.5\nEC: 99.0")
    assert bad == {}

    txt_report = tmp_path / "sample_card.txt"
    txt_report.write_text(sample_text, encoding="utf-8")
    res = extract_soil_report_draft(txt_report)
    assert res["ok"] is True
    assert res["verified"] is False
    assert "UNVERIFIED DRAFT" in res["message"]
    assert isinstance(ocr_capabilities()["pdf_text_available"], bool)


@pytest.mark.live
def test_live_public_apis_end_to_end() -> None:
    weather = fetch_open_meteo_weather("Guntur", latitude=16.30, longitude=80.44)
    assert weather["provider_name"] == "Open-Meteo API"
    assert len(weather["forecast_days"]) == 5

    history = fetch_nasa_power_history(16.30, 80.44)
    assert len(history) >= 10
    assert history[0]["provider_name"] == "NASA POWER API"

    soil = fetch_soilgrids_reference(16.30, 80.44)
    assert soil["source"] == "ISRIC SoilGrids v2.0"
    assert "phh2o" in soil["values"]


def test_field_data_validator_accepts_valid_and_rejects_bad_rows(tmp_path: Path) -> None:
    good = tmp_path / "good_risk.csv"
    pd.DataFrame([
        {
            "temperature": 24.0, "humidity": 82.0, "rainfall": 15.0,
            "previous_occurrence": 1, "crop_key": "rice",
            "growth_stage": "Vegetative", "risk_level": "High",
            "location_group": "Guntur",
        },
        {
            "temperature": 31.0, "humidity": 48.0, "rainfall": 0.0,
            "previous_occurrence": 0, "crop_key": "cotton",
            "growth_stage": "Maturity", "risk_level": "Low",
            "location_group": "Warangal",
        },
    ]).to_csv(good, index=False)
    rep_ok = validate_csv("disease-risk", good)
    assert rep_ok["ok"] is True
    assert rep_ok["rows"] == 2

    bad = tmp_path / "bad_crop.csv"
    pd.DataFrame([
        {
            "N": 90, "P": 40, "K": 40, "temperature": 26, "humidity": 75,
            "ph": 18.0, "rainfall": 800, "label": "rice",
        }
    ]).to_csv(bad, index=False)
    rep_bad = validate_csv("crop", bad)
    assert rep_bad["ok"] is False
    assert rep_bad["range_errors"] == 1

