from __future__ import annotations

from pathlib import Path

from database.db_manager import DatabaseManager
from tools.merge_app_data import merge_app_data


def _add_saved_records(db: DatabaseManager) -> None:
    db.add_farmer({
        "farmer_id": "FRM-REAL-001",
        "full_name": "Test Farmer",
        "mobile_number": "+919876543210",
        "village": "Test Village",
        "district": "Test District",
        "state": "Test State",
    })
    db.add_land({
        "land_id": "LND-REAL-001",
        "farmer_id": "FRM-REAL-001",
        "land_area": 1.0,
        "area_unit": "hectare",
        "area_hectares": 1.0,
        "village_location": "Test Village",
        "soil_type": "Loam",
        "is_demo": 0,
    })
    db.add_soil_test({
        "land_id": "LND-REAL-001",
        "farmer_id": "FRM-REAL-001",
        "ph": 6.5,
        "ec": 0.7,
        "nitrogen": 200,
        "phosphorus": 18,
        "potassium": 190,
        "organic_carbon": 0.5,
        "soil_texture": "Loam",
        "soil_depth_cm": 75,
        "drainage": "Well Drained",
        "test_date": "2026-01-01",
        "lab_name": "Test Lab",
        "is_demo": 0,
    })
    db.save_weather_record({
        "location_name": "Test Farm",
        "temperature_c": 25,
        "humidity_pct": 70,
        "rainfall_mm": 4,
        "wind_kmh": 3,
        "forecast_summary": "Test observation",
        "data_source_type": "Manual Entry",
        "provider_name": "Test",
    })


def test_merge_preserves_demo_data_and_imports_saved_records(tmp_path: Path) -> None:
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    source = DatabaseManager(source_path)
    target = DatabaseManager(target_path)
    _add_saved_records(source)
    target_demo_count = len(target.get_farmers())

    result = merge_app_data(source_path, target_path)

    assert result["backup_path"]
    assert Path(result["backup_path"]).is_file()
    assert result["counts"]["farmers.inserted"] == 1
    assert result["counts"]["lands.inserted"] == 1
    assert result["counts"]["soil_tests.inserted"] == 1
    assert result["counts"]["weather_records.inserted"] == 1
    assert len(target.get_farmers()) == target_demo_count + 1
    assert len(target.get_lands("FRM-REAL-001")) == 1
    assert len(target.get_soil_tests(land_id="LND-REAL-001")) == 1
    assert len(target.get_weather_history()) == 2


def test_merge_is_repeatable_and_dry_run_does_not_write(tmp_path: Path) -> None:
    source_path = tmp_path / "source.db"
    target_path = tmp_path / "target.db"
    source = DatabaseManager(source_path)
    target = DatabaseManager(target_path)
    _add_saved_records(source)

    preview = merge_app_data(source_path, target_path, dry_run=True)
    assert preview["dry_run"] is True
    assert len(target.get_farmers()) == 2

    merge_app_data(source_path, target_path)
    repeated = merge_app_data(source_path, target_path)
    assert repeated["counts"]["farmers.duplicates"] == 1
    assert len(target.get_farmers()) == 3
    assert len(target.get_lands("FRM-REAL-001")) == 1
    assert len(target.get_soil_tests(land_id="LND-REAL-001")) == 1
