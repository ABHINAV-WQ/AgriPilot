"""Unit and Integration Tests for AgriPilot Core Logic & ML Pipelines."""

from __future__ import annotations

import sys
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.db_manager import DatabaseManager
from build_app import bundled_resources
from services.app_paths import user_data_dir
from tools.check_translations import audit_translation_files
from tools.draft_translations import _translate_bundle
from ml.disease_risk_model import REQUIRED_COLUMNS as DISEASE_RISK_REQUIRED_COLUMNS
from ml.cnn_disease_model import PlantDiseaseCNN
from ml.crop_model import CropRecommender
from ml.disease_risk_model import DiseaseRiskPredictor
from services.asset_generator import ensure_all_assets
from services.fertilizer_engine import calculate_fertilizer_plan, convert_to_hectares
from services.report_service import generate_farmer_pdf_report
from services.soil_analyzer import analyze_soil_health, evaluate_land_suitability
from services.ai_assistant import FarmingAssistant
from services.connectivity import has_internet_connection
from services.local_config import load_local_env
from services.soilgrids_service import fetch_soilgrids_reference
from services.weather_service import fetch_nasa_power_history


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    db_file = tmp_path / "test_agripilot.db"
    return DatabaseManager(db_path=db_file)


def test_internet_check_accepts_successful_https_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        status_code = 204
        text = ""

    monkeypatch.setattr("services.connectivity.requests.get", lambda *args, **kwargs: FakeResponse())
    assert has_internet_connection() is True


def test_internet_check_rejects_offline_and_captive_portal(monkeypatch: pytest.MonkeyPatch) -> None:
    class CaptivePortalResponse:
        status_code = 200
        text = "<html>Sign in to Wi-Fi</html>"

    def fake_get(*args: object, **kwargs: object) -> CaptivePortalResponse:
        return CaptivePortalResponse()

    monkeypatch.setattr("services.connectivity.requests.get", fake_get)
    assert has_internet_connection() is False

    def offline_get(*args: object, **kwargs: object) -> None:
        import requests

        raise requests.ConnectionError("offline")

    monkeypatch.setattr("services.connectivity.requests.get", offline_get)
    assert has_internet_connection() is False


def test_database_seed_and_crud(temp_db: DatabaseManager, tmp_path: Path) -> None:
    farmers = temp_db.get_farmers()
    assert len(farmers) >= 2
    assert all(f["is_demo"] == 1 for f in farmers)

    temp_db.add_farmer({
        "farmer_id": "FRM-TEST-01",
        "full_name": "Test Farmer",
        "mobile_number": "0000000000",
        "village": "Test Village",
        "district": "Test District",
        "state": "Andhra Pradesh",
        "preferred_language": "te",
        "experience_years": 12,
        "is_demo": 0,
    })
    f = temp_db.get_farmer("FRM-TEST-01")
    assert f is not None
    assert f["full_name"] == "Test Farmer"

    area_ha = convert_to_hectares(2.5, "acre")
    assert abs(area_ha - 1.0117) < 0.001

    temp_db.add_land({
        "land_id": "LND-TEST-01",
        "farmer_id": "FRM-TEST-01",
        "land_area": 2.5,
        "area_unit": "acre",
        "area_hectares": area_ha,
        "village_location": "Test Village Block A",
        "soil_type": "Alluvial / Clay Loam",
        "irrigation_available": 1,
        "water_source": "Canal",
        "previous_crop": "Paddy",
        "ownership_info": "Owned",
    })
    tid = temp_db.add_soil_test({
        "land_id": "LND-TEST-01",
        "farmer_id": "FRM-TEST-01",
        "ph": 6.7,
        "ec": 0.9,
        "nitrogen": 230.0,
        "phosphorus": 15.0,
        "potassium": 190.0,
        "organic_carbon": 0.58,
        "soil_texture": "Clay Loam",
        "soil_depth_cm": 80.0,
        "drainage": "Moderately Drained",
        "test_date": "2026-12-01",
        "lab_name": "Test Lab",
    })
    assert tid > 0

    backup = temp_db.backup_database(tmp_path / "backup.db")
    assert backup.exists() and backup.stat().st_size > 0


def test_fertilizer_dap_nitrogen_deduction_and_overflow_warning() -> None:
    # Normal case: Rice (120 N, 60 P2O5, 40 K2O) with medium NPK soil
    req_rice = {
        "crop_key": "rice", "region": "South India", "season": "Kharif",
        "variety": "BPT-5204", "required_n_kg_ha": 120.0,
        "required_p2o5_kg_ha": 60.0, "required_k2o_kg_ha": 40.0,
        "source_name": "ANGRAU", "publication_year": 2023,
    }
    plan = calculate_fertilizer_plan(req_rice, soil_n=320.0, soil_p=18.0, soil_k=190.0, land_area_ha=2.0)
    # DAP = 60 / 0.46 = 130.43 kg/ha; N from DAP = 130.43 * 0.18 = 23.48 kg/ha
    # Remaining N = 120 - 23.48 = 96.52 -> Urea = 96.52 / 0.46 = 209.83 kg/ha
    assert plan["needs_review"] is False
    assert abs(plan["dap_kg_ha"] - (60.0 / 0.46)) < 0.1
    assert abs(plan["n_from_dap_kg_ha"] - (plan["dap_kg_ha"] * 0.18)) < 0.1
    assert abs(plan["urea_kg_ha"] - ((120.0 - plan["n_from_dap_kg_ha"]) / 0.46)) < 0.2
    assert abs(plan["total_dap_kg"] - plan["dap_kg_ha"] * 2.0) < 0.2

    # Critical Edge Case: Chickpea/Legume (20 N, 50 P2O5, 20 K2O) with high soil N (adjusts N to 15 kg/ha)
    # Low soil P (adjusts P2O5 to 62.5 kg/ha -> DAP ~135.87 kg/ha -> N from DAP ~24.46 kg/ha > 15 kg/ha!)
    req_chickpea = {
        "crop_key": "chickpea", "region": "All India", "season": "Rabi",
        "variety": "JG-11", "required_n_kg_ha": 20.0,
        "required_p2o5_kg_ha": 50.0, "required_k2o_kg_ha": 20.0,
        "source_name": "ICAR-IIPR", "publication_year": 2023,
    }
    warn_plan = calculate_fertilizer_plan(req_chickpea, soil_n=600.0, soil_p=6.0, soil_k=150.0, land_area_ha=1.0)
    assert warn_plan["needs_review"] is True
    assert warn_plan["urea_kg_ha"] == 0.0
    assert "REVIEW REQUIRED" in warn_plan["warning_message"]


def test_soil_health_and_suitability(temp_db: DatabaseManager) -> None:
    land = temp_db.get_lands()[0]
    test = temp_db.get_soil_tests()[0]
    rules = temp_db.get_suitability_rules()
    rice_rule = next(r for r in rules if r["crop_key"] == "rice")

    health = analyze_soil_health(test, crop_rule=rice_rule)
    assert health["overall_status"] in ("Green", "Yellow", "Orange", "Red")
    assert len(health["findings"]) >= 6

    suit = evaluate_land_suitability(land, test, None, "Kharif", rules)
    assert len(suit) == len(rules)
    assert all(s["suitability_class"] in ("S1", "S2", "S3", "N") for s in suit)


def test_ml_crop_and_disease_models_and_pdf(temp_db: DatabaseManager, tmp_path: Path) -> None:
    ensure_all_assets()
    catalog = {c["crop_key"]: c for c in temp_db.get_crops()}

    rec = CropRecommender()
    pred = rec.predict_top3({"N": 95, "P": 48, "K": 42, "temperature": 27, "humidity": 82, "ph": 6.4, "rainfall": 1450, "season": "Kharif"}, catalog)
    assert len(pred["suggestions"]) == 3
    assert pred["suggestions"][0]["score_pct"] > 0

    # Test missing value imputation
    pred_imp = rec.predict_top3({"N": "", "P": 50, "K": 40, "ph": 6.5}, catalog)
    assert len(pred_imp["imputed_fields"]) >= 3

    risk_ml = DiseaseRiskPredictor()
    dis = [d for d in temp_db.get_all_diseases() if d["crop_key"] == "rice"]
    r_res = risk_ml.predict_risk("rice", 26.0, 88.0, 35.0, "Vegetative", True, dis, "Manual Entry")
    assert r_res["risk_level"] in ("Low", "Medium", "High")

    cnn = PlantDiseaseCNN()
    dis_cat = {d["class_label"]: d for d in temp_db.get_all_diseases()}
    scan = cnn.predict_leaf(str(ROOT / "assets" / "disease_images" / "sample_early_blight_leaf.png"), "tomato", dis_cat)
    assert scan["confidence_pct"] > 0

    farmer = temp_db.get_farmers()[0]
    land = temp_db.get_lands(farmer["farmer_id"])[0]
    test = temp_db.get_soil_tests(land_id=land["land_id"])[0]
    pdf_path = generate_farmer_pdf_report(
        tmp_path / "test_report.pdf",
        farmer=farmer, land=land, soil_test=test,
        soil_analysis=analyze_soil_health(test),
        suitability_top=evaluate_land_suitability(land, test, None, "Kharif", temp_db.get_suitability_rules()),
        crop_rec=None, fert_rec=None, disease_risk=None, disease_scan=scan,
        cultivation_stages=temp_db.get_cultivation_guide("rice"),
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 5000


def test_external_ai_requires_opt_in_config(monkeypatch: pytest.MonkeyPatch, temp_db: DatabaseManager) -> None:
    from services.i18n import AppContext, Translator
    import requests

    ctx = AppContext(temp_db, Translator(default_lang="en"))
    assistant = FarmingAssistant(ctx)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AI_API_KEY", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.setattr(
        "services.ai_assistant.requests.get",
        lambda *args, **kwargs: (_ for _ in ()).throw(requests.ConnectionError("offline")),
    )
    monkeypatch.setattr(
        "services.ai_assistant.requests.post",
        lambda *args, **kwargs: (_ for _ in ()).throw(requests.ConnectionError("offline")),
    )
    assert assistant.external_status()[0] is False
    ok, message = assistant.external_answer("Summary", "No external data")
    assert ok is False
    assert "ollama" in message.lower()


def test_ollama_local_api_answer(monkeypatch: pytest.MonkeyPatch, temp_db: DatabaseManager) -> None:
    from services.i18n import AppContext, Translator

    ctx = AppContext(temp_db, Translator(default_lang="en"))
    assistant = FarmingAssistant(ctx)
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2")
    captured = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {"message": {"content": "Answer from local model"}}

    def fake_post(url: str, **kwargs):
        captured["url"] = url
        captured["payload"] = kwargs["json"]
        return FakeResponse()

    monkeypatch.setattr("services.ai_assistant.requests.post", fake_post)
    ok, answer = assistant.external_answer("What is my soil status?", "Saved pH: 6.5")
    assert ok is True
    assert answer == "Answer from local model"
    assert captured["url"] == "http://localhost:11434/api/chat"
    assert "Saved pH: 6.5" in captured["payload"]["messages"][1]["content"]
    assert "general farming questions" in captured["payload"]["messages"][0]["content"]


def test_assistant_request_runs_off_the_ui_thread() -> None:
    import threading
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
    from ui.ai_assistant import _AssistantRequestThread

    app = QCoreApplication.instance() or QCoreApplication([])
    main_thread_id = threading.get_ident()
    worker_thread_ids = []
    results = []

    class FakeAssistant:
        def external_answer(self, question: str, context: str) -> tuple[bool, str]:
            worker_thread_ids.append(threading.get_ident())
            return True, f"{question}: {context}"

    loop = QEventLoop()
    worker = _AssistantRequestThread(FakeAssistant(), "question", "context")
    worker.completed.connect(lambda ok, answer: results.append((ok, answer)))
    worker.finished.connect(loop.quit)
    QTimer.singleShot(5000, loop.quit)
    worker.start()
    loop.exec()
    worker.wait()

    assert results == [(True, "question: context")]
    assert worker_thread_ids and worker_thread_ids[0] != main_thread_id
    worker.deleteLater()
    app.processEvents()


def test_local_env_config_loads_without_overriding_existing_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / ".env"
    config.write_text('TEST_AI_KEY="local-value"\nTEST_AI_MODEL=example-model\n', encoding="utf-8")
    monkeypatch.setenv("TEST_AI_MODEL", "already-set")

    load_local_env(config)

    assert os.environ["TEST_AI_KEY"] == "local-value"
    assert os.environ["TEST_AI_MODEL"] == "already-set"


def test_packaged_resources_exclude_local_database_and_raw_plantvillage() -> None:
    resources = bundled_resources()
    destinations = [destination for _, destination in resources]
    source_paths = [source for source, _ in resources]

    assert "database" in destinations
    assert any(path.name == "schema.sql" for path in source_paths)
    assert not any(path.name == "agripilot.db" for path in source_paths)
    assert not any(path.name == "PlantVillage" for path in source_paths)
    assert not any(path.name == "crop_recommendation_real.csv" for path in source_paths)


def test_user_data_directory_uses_platform_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("services.app_paths.sys.platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert user_data_dir() == tmp_path / "Roaming" / "AgriPilot"

    monkeypatch.setattr("services.app_paths.sys.platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg-data"))
    assert user_data_dir() == tmp_path / "xdg-data" / "AgriPilot"


def test_translation_audit_reports_missing_keys_and_placeholder_mismatches(
    tmp_path: Path,
) -> None:
    (tmp_path / "en.json").write_text(
        '{"complete": "Hello {name}", "missing": "Save"}', encoding="utf-8"
    )
    (tmp_path / "te.json").write_text(
        '{"complete": "నమస్కారం"}', encoding="utf-8"
    )
    report = audit_translation_files(tmp_path, languages={"en": (), "te": ()})

    assert report["languages"]["te"]["coverage_pct"] == 50.0
    assert report["languages"]["te"]["missing_keys"] == ["missing"]
    assert report["languages"]["te"]["placeholder_mismatches"] == ["complete"]
    assert any("placeholder mismatch" in error for error in report["errors"])


def test_translation_draft_preserves_key_order_and_placeholders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        @staticmethod
        def json() -> list:
            return [[
                ["@@0000@@ नमस्कार {name}\n"],
                ["@@0001@@ आगे बढ़ें"],
            ], "en"]

    monkeypatch.setattr("tools.draft_translations.requests.get", lambda *args, **kwargs: FakeResponse())
    translated = _translate_bundle(
        {"welcome": "Hello {name}", "next": "Continue"},
        "hi",
    )

    assert translated == {"welcome": "नमस्कार {name}", "next": "आगे बढ़ें"}


def test_field_validation_templates_match_model_input_columns() -> None:
    import csv

    template_root = ROOT / "data" / "validation_templates"
    expected = {
        "crop_field_observations.csv": {
            "N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"
        },
        "disease_risk_observations.csv": set(DISEASE_RISK_REQUIRED_COLUMNS),
        "leaf_disease_observations.csv": {
            "image_path", "plant_group", "location_group", "crop_key",
            "confirmed_class", "label_source", "review_status",
        },
    }

    for filename, required_columns in expected.items():
        with (template_root / filename).open(encoding="utf-8", newline="") as template:
            reader = csv.DictReader(template)
            assert required_columns.issubset(reader.fieldnames or [])
            assert next(reader, None) is None


def test_nasa_power_history_parses_gridded_daily_values(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "properties": {
                    "parameter": {
                        "T2M": {"20250101": 24.5},
                        "PRECTOTCORR": {"20250101": 2.0},
                        "RH2M": {"20250101": 74.0},
                    }
                }
            }

    monkeypatch.setattr("services.weather_service.requests.get", lambda *args, **kwargs: FakeResponse())
    records = fetch_nasa_power_history(16.3, 80.44, "2025-01-01", "2025-01-01")
    assert records == [{
        "date": "2025-01-01",
        "temperature_c": 24.5,
        "rainfall_mm": 2.0,
        "humidity_pct": 74.0,
        "data_source_type": "Historical",
        "provider_name": "NASA POWER API",
    }]


def test_weather_record_keeps_historical_observation_date(temp_db: DatabaseManager) -> None:
    record_id = temp_db.save_weather_record({
        "location_name": "Test Location",
        "latitude": 16.3,
        "longitude": 80.44,
        "temperature_c": 24.5,
        "humidity_pct": 74.0,
        "rainfall_mm": 0.0,
        "data_source_type": "Historical",
        "provider_name": "NASA POWER API",
        "recorded_at": "2025-01-01 12:00:00",
    })
    saved = next(row for row in temp_db.get_weather_history(100) if row["weather_id"] == record_id)
    assert saved["recorded_at"] == "2025-01-01 12:00:00"


def test_soilgrids_normalizes_map_value_units(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "properties": {
                    "layers": [
                        {
                            "name": "phh2o",
                            "unit_measure": {"d_factor": 10},
                            "depths": [{"values": {"mean": 65}}],
                        },
                        {
                            "name": "soc",
                            "unit_measure": {"d_factor": 10},
                            "depths": [{"values": {"mean": 120}}],
                        },
                    ]
                }
            }

    monkeypatch.setattr("services.soilgrids_service.requests.get", lambda *args, **kwargs: FakeResponse())
    result = fetch_soilgrids_reference(16.3, 80.44)
    assert result["values"]["phh2o"] == 6.5
    assert result["values"]["soc"] == 12.0
    assert result["values"]["clay"] is None
