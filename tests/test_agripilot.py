"""Unit and Integration Tests for AgriPilot Core Logic & ML Pipelines."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.db_manager import DatabaseManager
from ml.cnn_disease_model import PlantDiseaseCNN
from ml.crop_model import CropRecommender
from ml.disease_risk_model import DiseaseRiskPredictor
from services.asset_generator import ensure_all_assets
from services.fertilizer_engine import calculate_fertilizer_plan, convert_to_hectares
from services.report_service import generate_farmer_pdf_report
from services.soil_analyzer import analyze_soil_health, evaluate_land_suitability


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    db_file = tmp_path / "test_agripilot.db"
    return DatabaseManager(db_path=db_file)


def test_database_seed_and_crud(temp_db: DatabaseManager, tmp_path: Path) -> None:
    farmers = temp_db.get_farmers()
    assert len(farmers) >= 2
    assert all(f["is_demo"] == 1 for f in farmers)

    temp_db.add_farmer({
        "farmer_id": "FRM-TEST-01",
        "full_name": "Srinivas Rao",
        "mobile_number": "9988776655",
        "village": "Tenali",
        "district": "Guntur",
        "state": "Andhra Pradesh",
        "preferred_language": "te",
        "experience_years": 12,
        "is_demo": 0,
    })
    f = temp_db.get_farmer("FRM-TEST-01")
    assert f is not None
    assert f["full_name"] == "Srinivas Rao"

    area_ha = convert_to_hectares(2.5, "acre")
    assert abs(area_ha - 1.0117) < 0.001

    temp_db.add_land({
        "land_id": "LND-TEST-01",
        "farmer_id": "FRM-TEST-01",
        "land_area": 2.5,
        "area_unit": "acre",
        "area_hectares": area_ha,
        "village_location": "Tenali Block A",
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
        "lab_name": "Guntur Lab",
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
