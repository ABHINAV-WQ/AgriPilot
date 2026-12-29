"""SQLite Database Manager for AgriPilot.

Handles schema initialization, reference catalog seeding, clearly labeled demo
records, CRUD operations across all 16 tables, and safe SQLite backups.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from services.app_paths import user_data_dir


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = (
    user_data_dir() / "agripilot.db"
    if getattr(sys, "frozen", False)
    else BASE_DIR / "database" / "agripilot.db"
)
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"


class DatabaseManager:
    """Thread-safe SQLite database access and initialization manager."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_database(self) -> None:
        """Create tables if missing and seed reference catalogs + demo data."""
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.executescript(schema_sql)
            self._seed_fertilizers(conn)
            self._seed_crops_and_rules(conn)
            self._seed_diseases(conn)
            self._seed_cultivation_guides(conn)
            self._seed_demo_records_if_empty(conn)

    def _seed_fertilizers(self, conn: sqlite3.Connection) -> None:
        fert_path = BASE_DIR / "data" / "fertilizer_reference" / "fertilizers.json"
        if not fert_path.exists():
            return
        data = json.loads(fert_path.read_text(encoding="utf-8"))
        for f in data.get("fertilizers", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO fertilizers (name_en, name_te, n_pct, p2o5_pct, k2o_pct, bag_weight_kg, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["name_en"],
                    f["name_te"],
                    f["n_pct"],
                    f["p2o5_pct"],
                    f["k2o_pct"],
                    f["bag_weight_kg"],
                    f.get("notes", ""),
                ),
            )

    def _seed_crops_and_rules(self, conn: sqlite3.Connection) -> None:
        catalog_path = BASE_DIR / "data" / "crop_profiles" / "crops_catalog.json"
        if not catalog_path.exists():
            return
        data = json.loads(catalog_path.read_text(encoding="utf-8"))
        for c in data.get("crops", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO crops (
                    crop_key, name_en, name_te, scientific_name, category,
                    seasons, duration_days, image_path, summary_en, summary_te
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    c["crop_key"],
                    c["name_en"],
                    c["name_te"],
                    c["scientific_name"],
                    c["category"],
                    c["seasons"],
                    c["duration_days"],
                    c["image_path"],
                    c["summary_en"],
                    c["summary_te"],
                ),
            )
            existing_rule = conn.execute(
                "SELECT rule_id FROM crop_suitability_rules WHERE crop_key = ?",
                (c["crop_key"],),
            ).fetchone()
            if not existing_rule:
                s = c["suitability"]
                conn.execute(
                    """
                    INSERT INTO crop_suitability_rules (
                        crop_key, ph_s1_min, ph_s1_max, ph_s2_min, ph_s2_max, ph_s3_min, ph_s3_max,
                        ec_s1_max, ec_s2_max, ec_s3_max, min_depth_s1, min_depth_s2,
                        preferred_textures, preferred_drainage, temp_min, temp_max,
                        rainfall_min, rainfall_max, water_requirement, seasons, varieties, agronomic_source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["crop_key"],
                        s["ph_s1_min"], s["ph_s1_max"],
                        s["ph_s2_min"], s["ph_s2_max"],
                        s["ph_s3_min"], s["ph_s3_max"],
                        s["ec_s1_max"], s["ec_s2_max"], s["ec_s3_max"],
                        s["min_depth_s1"], s["min_depth_s2"],
                        json.dumps(s["preferred_textures"]),
                        json.dumps(s["preferred_drainage"]),
                        s["temp_min"], s["temp_max"],
                        s["rainfall_min"], s["rainfall_max"],
                        s["water_requirement"],
                        json.dumps(s["seasons"]),
                        json.dumps(s["varieties"]),
                        s["agronomic_source"],
                    ),
                )
            existing_req = conn.execute(
                "SELECT req_id FROM crop_requirements WHERE crop_key = ?",
                (c["crop_key"],),
            ).fetchone()
            if not existing_req:
                for req in c.get("requirements", []):
                    conn.execute(
                        """
                        INSERT INTO crop_requirements (
                            crop_key, region, season, variety, growth_stage,
                            required_n_kg_ha, required_p2o5_kg_ha, required_k2o_kg_ha,
                            target_yield_q_ha, source_name, publication_year
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            c["crop_key"],
                            req["region"],
                            req["season"],
                            req["variety"],
                            req["growth_stage"],
                            req["required_n_kg_ha"],
                            req["required_p2o5_kg_ha"],
                            req["required_k2o_kg_ha"],
                            req.get("target_yield_q_ha", 0),
                            req["source_name"],
                            req["publication_year"],
                        ),
                    )

    def _seed_diseases(self, conn: sqlite3.Connection) -> None:
        dis_path = BASE_DIR / "data" / "disease_knowledge" / "diseases.json"
        if not dis_path.exists():
            return
        data = json.loads(dis_path.read_text(encoding="utf-8"))
        for d in data.get("diseases", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO disease_records (
                    class_label, crop_key, disease_name_en, disease_name_te,
                    is_healthy, pathogen_type, symptoms_en, symptoms_te,
                    next_steps_en, next_steps_te, prevention_en, prevention_te,
                    favorable_conditions, reference_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["class_label"], d["crop_key"], d["disease_name_en"], d["disease_name_te"],
                    d["is_healthy"], d["pathogen_type"], d["symptoms_en"], d["symptoms_te"],
                    d["next_steps_en"], d["next_steps_te"], d["prevention_en"], d["prevention_te"],
                    d["favorable_conditions"], d["reference_source"],
                ),
            )

    def _seed_cultivation_guides(self, conn: sqlite3.Connection) -> None:
        guide_path = BASE_DIR / "data" / "crop_profiles" / "cultivation_guides.json"
        if not guide_path.exists():
            return
        data = json.loads(guide_path.read_text(encoding="utf-8"))
        templates = data.get("stages_template", [])
        overrides = data.get("crop_overrides", {})
        crops = [r["crop_key"] for r in conn.execute("SELECT crop_key, name_en, name_te FROM crops").fetchall()]
        existing = conn.execute("SELECT COUNT(*) FROM cultivation_guides").fetchone()[0]
        if existing > 0:
            return

        default_stages = {
            1: ("Deep summer ploughing and fine tilth leveling; incorporate 5 t/ha FYM.", "వేసవిలో లోతు దుక్కి చేసి హెక్టారుకు 5 టన్నుల పశువుల ఎరువు వేయండి.", "2-3 weeks before sowing", "విత్తనానికి 2-3 వారాల ముందు", "Ensure proper field drainage channels.", "పొలంలో నీరు నిలవకుండా కాలువలు ఏర్పాటు చేయండి."),
            2: ("Choose certified, region-adapted variety from agricultural university/KVK.", "విశ్వవిద్యాలయం సిఫార్సు చేసిన ధృవీకరించిన విత్తన రకాన్ని ఎంచుకోండి.", "Before season onset", "సీజన్ ప్రారంభానికి ముందు", "Check seed tag validity and >80% germination.", "విత్తన ట్యాగ్ గడువు మరియు 80% మొలక శాతం పరిశీలించండి."),
            3: ("Treat seed with recommended bio-agent (Trichoderma/Rhizobium) or approved fungicide.", "ట్రైకోడెర్మా లేదా రైజోబియం వంటి జీవ ఎరువులతో విత్తన శుద్ధి చేయండి.", "24 hours before sowing", "విత్తడానికి 24 గంటల ముందు", "Use protective gloves; dry treated seed in shade.", "చేతి తొడుగులు వాడండి మరియు విత్తనాలను నీడలో ఆరబెట్టండి."),
            4: ("Sow at recommended row-to-row spacing and 3-5 cm depth with adequate soil moisture.", "తగిన తేమ ఉన్నప్పుడు సిఫార్సు చేసిన దూరంలో మరియు లోతులో విత్తండి.", "Optimal regional sowing window", "సరైన ప్రాంతీయ విత్తన కాలంలో", "Avoid sowing in waterlogged or bone-dry soil.", "నీరు నిలిచిన లేదా పూర్తిగా ఎండిన నేలలో విత్తవద్దు."),
            5: ("Provide critical-stage irrigation avoiding both moisture stress and waterlogging.", "కీలక దశల్లో తగినంత నీరు అందించండి; నీరు నిలవకుండా చూడండి.", "At branching, flowering & grain/pod filling", "కొమ్మలు, పూత మరియు గింజ కట్టే దశల్లో", "Adopt drip/sprinkler or alternate furrow irrigation where feasible.", "వీలైతే డ్రిప్ లేదా స్ప్రింక్లర్ పద్ధతిని పాటించండి."),
            6: ("Apply basal P2O5 & K2O and split Nitrogen doses as per AgriPilot Fertilizer Plan.", "ఆగ్రీపైలట్ ప్రణాళిక ప్రకారం భాస్వరం, పొటాష్ మరియు నత్రజని దఫాలుగా వేయండి.", "Basal + 25-30 DAS + 45-55 DAS", "విత్తేటప్పుడు + 25-30 రోజులకు + 45-55 రోజులకు", "Never apply Urea on dry soil or during heavy rain forecast.", "పొడి నేలలో లేదా భారీ వర్ష సూచన ఉన్నప్పుడు యూరియా వేయకండి."),
            7: ("Keep field weed-free during critical first 30-45 days via inter-cultivation or hand weeding.", "మొదటి 30-45 రోజులు అంతర కృషి లేదా చేతితో కలుపు నివారించండి.", "20 DAS and 40 DAS", "విత్తిన 20 మరియు 40 రోజులకు", "Remove weeds before flowering to prevent seed bank buildup.", "కలుపు మొక్కలు పూతకు రాకముందే తీసివేయండి."),
            8: ("Scout crop weekly using sticky/pheromone traps and AgriPilot Risk & Leaf modules.", "వారానికోసారి పొలం పరిశీలించి అట్టలు/లింగాకర్షక బుట్టలు మరియు ఆగ్రీపైలట్ టూల్స్ వాడండి.", "Weekly from seedling to maturity", "మొలక దశ నుండి కోత వరకు ప్రతి వారం", "Verify symptoms with KVK before any chemical application.", "రసాయనాలు వాడే ముందు నిపుణుల సలహా తప్పనిసరి."),
            9: ("Track canopy vigor, flowering uniformity, and micronutrient deficiency signs.", "పంట పెరుగుదల, పూత మరియు సూక్ష్మపోషక లోపాలను గమనించండి.", "Every 15 days", "ప్రతి 15 రోజులకు ఒకసారి", "Correct Zn/Fe/B foliar deficiency promptly if observed.", "జింక్/ఇనుము లోపం కనిపిస్తే త్వరగా సరిదిద్దండి."),
            10: ("Harvest at physiological maturity when pods/ears/fruits reach characteristic color.", "పంట పూర్తిగా పక్వానికి వచ్చిన తర్వాత సరైన సమయంలో కోత కోయండి.", "At crop maturity window", "పంట పక్వ దశలో", "Harvest during dry weather to preserve grain quality.", "పొడి వాతావరణంలో కోత కోయడం వల్ల నాణ్యత బాగుంటుంది."),
            11: ("Dry produce safely to recommended storage moisture, grade, and store in clean dry bags.", "దిగుబడిని శుభ్రం చేసి సురక్షిత తేమ వరకు ఆరబెట్టి పొడి సంచుల్లో నిల్వ చేయండి.", "Immediately after harvest", "కోత తర్వాత వెంటనే", "Keep bags on pallets away from moisture and rodents.", "సంచులను తేమ తగలకుండా చెక్క పలకలపై నిల్వ చేయండి.")
        }

        for crop_key in crops:
            crop_ov = overrides.get(crop_key, {})
            for tpl in templates:
                snum = tpl["stage_number"]
                ov = crop_ov.get(str(snum))
                if ov:
                    act_en, act_te = ov["activity_en"], ov["activity_te"]
                    tim_en, tim_te = ov["timing_en"], ov["timing_te"]
                    pre_en, pre_te = ov["precautions_en"], ov["precautions_te"]
                    ins_en, ins_te = ov["crop_instructions_en"], ov["crop_instructions_te"]
                else:
                    d = default_stages[snum]
                    act_en, act_te, tim_en, tim_te, pre_en, pre_te = d
                    ins_en = f"Follow state agricultural university spacing and input schedule for {crop_key.title()}."
                    ins_te = f"{crop_key.title()} పంట కోసం స్థానిక వ్యవసాయ విశ్వవిద్యాలయ సిఫార్సులను అనుసరించండి."
                conn.execute(
                    """
                    INSERT INTO cultivation_guides (
                        crop_key, stage_number, stage_key, stage_name_en, stage_name_te,
                        activity_en, activity_te, timing_en, timing_te,
                        precautions_en, precautions_te, crop_instructions_en, crop_instructions_te, image_path
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        crop_key, snum, tpl["stage_key"], tpl["stage_name_en"], tpl["stage_name_te"],
                        act_en, act_te, tim_en, tim_te, pre_en, pre_te, ins_en, ins_te, tpl["image_path"]
                    ),
                )

    def _seed_demo_records_if_empty(self, conn: sqlite3.Connection) -> None:
        count = conn.execute("SELECT COUNT(*) FROM farmers").fetchone()[0]
        if count > 0:
            return
        # Clearly labeled demonstration records (is_demo = 1)
        conn.execute(
            """
            INSERT INTO farmers (farmer_id, full_name, mobile_number, village, district, state, preferred_language, experience_years, is_demo)
            VALUES ('FRM-DEMO-001', 'Ramaiah Chowdary [DEMO]', '9876543210', 'Vuyyuru', 'Krishna', 'Andhra Pradesh', 'te', 14, 1)
            """
        )
        conn.execute(
            """
            INSERT INTO farmers (farmer_id, full_name, mobile_number, village, district, state, preferred_language, experience_years, is_demo)
            VALUES ('FRM-DEMO-002', 'Lakshmi Narayana [DEMO]', '9123456780', 'Siddipet', 'Siddipet', 'Telangana', 'en', 9, 1)
            """
        )
        conn.execute(
            """
            INSERT INTO lands (land_id, farmer_id, land_area, area_unit, area_hectares, village_location, soil_type, irrigation_available, water_source, previous_crop, ownership_info, is_demo)
            VALUES ('LND-DEMO-001', 'FRM-DEMO-001', 2.5, 'acre', 1.0117, 'Vuyyuru East Block', 'Alluvial / Clay Loam', 1, 'Canal + Borewell', 'Blackgram', 'Patta Owned (Demo)', 1)
            """
        )
        conn.execute(
            """
            INSERT INTO lands (land_id, farmer_id, land_area, area_unit, area_hectares, village_location, soil_type, irrigation_available, water_source, previous_crop, ownership_info, is_demo)
            VALUES ('LND-DEMO-002', 'FRM-DEMO-002', 1.5, 'hectare', 1.5, 'Siddipet North Survey 42', 'Red Sandy Loam', 1, 'Drip / Borewell', 'Cotton', 'Patta Owned (Demo)', 1)
            """
        )
        conn.execute(
            """
            INSERT INTO soil_tests (land_id, farmer_id, ph, ec, nitrogen, phosphorus, potassium, organic_carbon, soil_texture, soil_depth_cm, drainage, sulphur, zinc, boron, iron, test_date, lab_name, is_demo)
            VALUES ('LND-DEMO-001', 'FRM-DEMO-001', 6.8, 0.85, 240.0, 18.0, 210.0, 0.62, 'Clay Loam', 85.0, 'Moderately Drained', 14.0, 0.72, 0.55, 6.2, '2026-11-15', 'Krishna District Soil Lab [DEMO]', 1)
            """
        )
        conn.execute(
            """
            INSERT INTO soil_tests (land_id, farmer_id, ph, ec, nitrogen, phosphorus, potassium, organic_carbon, soil_texture, soil_depth_cm, drainage, sulphur, zinc, boron, iron, test_date, lab_name, is_demo)
            VALUES ('LND-DEMO-002', 'FRM-DEMO-002', 6.4, 0.55, 195.0, 12.0, 165.0, 0.42, 'Sandy Loam', 65.0, 'Well Drained', 9.5, 0.48, 0.40, 4.8, '2026-11-20', 'Siddipet KVK Lab [DEMO]', 1)
            """
        )
        conn.execute(
            """
            INSERT INTO weather_records (location_name, latitude, longitude, temperature_c, humidity_pct, rainfall_mm, wind_kmh, forecast_summary, data_source_type, provider_name)
            VALUES ('Krishna / Vuyyuru (Demo Baseline)', 16.36, 80.85, 28.5, 74.0, 18.0, 9.5, 'Partly cloudy, moderate humidity [Demo Baseline]', 'Manual Entry', 'Demo Baseline')
            """
        )
        conn.execute(
            """
            INSERT INTO application_history (farmer_id, land_id, module_name, action_type, summary_text, reference_id, is_demo)
            VALUES ('FRM-DEMO-001', 'LND-DEMO-001', 'System Init', 'SEED_DEMO', 'Loaded clearly labeled demonstration farmer, land, and soil test records.', 'FRM-DEMO-001', 1)
            """
        )

    # ---------------- Farmer CRUD ----------------
    def add_farmer(self, data: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO farmers (
                    farmer_id, full_name, mobile_number, village, district, state,
                    preferred_language, experience_years, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["farmer_id"], data["full_name"], data["mobile_number"],
                    data["village"], data["district"], data["state"],
                    data.get("preferred_language", "en"), int(data.get("experience_years", 0)),
                    int(data.get("is_demo", 0)),
                ),
            )
        self.log_history(data["farmer_id"], None, "Farmer Registration", "CREATE", f"Registered farmer {data['full_name']}", data["farmer_id"], int(data.get("is_demo", 0)))

    def update_farmer(self, farmer_id: str, data: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE farmers SET
                    full_name = ?, mobile_number = ?, village = ?, district = ?, state = ?,
                    preferred_language = ?, experience_years = ?, is_demo = ?, updated_at = datetime('now')
                WHERE farmer_id = ?
                """,
                (
                    data["full_name"], data["mobile_number"], data["village"],
                    data["district"], data["state"], data.get("preferred_language", "en"),
                    int(data.get("experience_years", 0)), int(data.get("is_demo", 0)), farmer_id,
                ),
            )
        self.log_history(farmer_id, None, "Farmer Registration", "UPDATE", f"Updated farmer {data['full_name']}", farmer_id)

    def delete_farmer(self, farmer_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM farmers WHERE farmer_id = ?", (farmer_id,))
        self.log_history(None, None, "Farmer Registration", "DELETE", f"Deleted farmer {farmer_id}", farmer_id)

    def get_farmers(self, search: str = "") -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if search.strip():
                like = f"%{search.strip()}%"
                rows = conn.execute(
                    """
                    SELECT * FROM farmers
                    WHERE farmer_id LIKE ? OR full_name LIKE ? OR mobile_number LIKE ? OR village LIKE ? OR district LIKE ?
                    ORDER BY is_demo ASC, created_at DESC
                    """,
                    (like, like, like, like, like),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM farmers ORDER BY is_demo ASC, created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def get_farmer(self, farmer_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM farmers WHERE farmer_id = ?", (farmer_id,)).fetchone()
            return dict(row) if row else None

    # ---------------- Land CRUD ----------------
    def add_land(self, data: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO lands (
                    land_id, farmer_id, land_area, area_unit, area_hectares,
                    village_location, soil_type, irrigation_available, water_source,
                    previous_crop, ownership_info, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["land_id"], data["farmer_id"], float(data["land_area"]),
                    data["area_unit"], float(data["area_hectares"]),
                    data["village_location"], data["soil_type"],
                    int(data.get("irrigation_available", 1)), data.get("water_source", "Borewell"),
                    data.get("previous_crop", ""), data.get("ownership_info", "Owned"),
                    int(data.get("is_demo", 0)),
                ),
            )
        self.log_history(data["farmer_id"], data["land_id"], "Land Registration", "CREATE", f"Registered land {data['land_id']} ({data['land_area']} {data['area_unit']})", data["land_id"], int(data.get("is_demo", 0)))

    def update_land(self, land_id: str, data: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE lands SET
                    farmer_id = ?, land_area = ?, area_unit = ?, area_hectares = ?,
                    village_location = ?, soil_type = ?, irrigation_available = ?,
                    water_source = ?, previous_crop = ?, ownership_info = ?,
                    updated_at = datetime('now')
                WHERE land_id = ?
                """,
                (
                    data["farmer_id"], float(data["land_area"]), data["area_unit"],
                    float(data["area_hectares"]), data["village_location"], data["soil_type"],
                    int(data.get("irrigation_available", 1)), data.get("water_source", "Borewell"),
                    data.get("previous_crop", ""), data.get("ownership_info", "Owned"), land_id,
                ),
            )
        self.log_history(data["farmer_id"], land_id, "Land Registration", "UPDATE", f"Updated land {land_id}", land_id)

    def delete_land(self, land_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM lands WHERE land_id = ?", (land_id,))

    def get_lands(self, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute(
                    """
                    SELECT l.*, f.full_name AS farmer_name
                    FROM lands l JOIN farmers f ON l.farmer_id = f.farmer_id
                    WHERE l.farmer_id = ?
                    ORDER BY l.created_at DESC
                    """,
                    (farmer_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT l.*, f.full_name AS farmer_name
                    FROM lands l JOIN farmers f ON l.farmer_id = f.farmer_id
                    ORDER BY l.is_demo ASC, l.created_at DESC
                    """
                ).fetchall()
            return [dict(r) for r in rows]

    def get_land(self, land_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT l.*, f.full_name AS farmer_name FROM lands l JOIN farmers f ON l.farmer_id = f.farmer_id WHERE l.land_id = ?",
                (land_id,),
            ).fetchone()
            return dict(row) if row else None

    # ---------------- Soil Tests ----------------
    def add_soil_test(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO soil_tests (
                    land_id, farmer_id, ph, ec, nitrogen, phosphorus, potassium, organic_carbon,
                    soil_texture, soil_depth_cm, drainage, sulphur, zinc, boron, iron,
                    test_date, lab_name, report_attachment_path, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["land_id"], data["farmer_id"], float(data["ph"]), float(data["ec"]),
                    float(data["nitrogen"]), float(data["phosphorus"]), float(data["potassium"]),
                    float(data["organic_carbon"]), data["soil_texture"], float(data["soil_depth_cm"]),
                    data["drainage"], data.get("sulphur"), data.get("zinc"), data.get("boron"), data.get("iron"),
                    data["test_date"], data["lab_name"], data.get("report_attachment_path", ""),
                    int(data.get("is_demo", 0)),
                ),
            )
            test_id = cur.lastrowid
        self.log_history(data["farmer_id"], data["land_id"], "Soil Testing", "CREATE", f"Recorded soil test #{test_id} (pH {data['ph']}, N {data['nitrogen']})", str(test_id), int(data.get("is_demo", 0)))
        return int(test_id)

    def get_soil_tests(self, land_id: Optional[str] = None, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            query = "SELECT * FROM soil_tests WHERE 1=1"
            params: List[Any] = []
            if land_id:
                query += " AND land_id = ?"
                params.append(land_id)
            if farmer_id:
                query += " AND farmer_id = ?"
                params.append(farmer_id)
            query += " ORDER BY test_date DESC, test_id DESC"
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_soil_test(self, test_id: int) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM soil_tests WHERE test_id = ?", (test_id,)).fetchone()
            return dict(row) if row else None

    # ---------------- Crops & Suitability & Requirements ----------------
    def get_crops(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM crops ORDER BY name_en").fetchall()]

    def get_crop_by_key(self, crop_key: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM crops WHERE crop_key = ?", (crop_key,)).fetchone()
            return dict(row) if row else None

    def get_suitability_rules(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT r.*, c.name_en, c.name_te, c.image_path, c.category
                FROM crop_suitability_rules r
                JOIN crops c ON r.crop_key = c.crop_key
                ORDER BY c.name_en
                """
            ).fetchall()
            result = []
            for row in rows:
                d = dict(row)
                d["preferred_textures"] = json.loads(d["preferred_textures"])
                d["preferred_drainage"] = json.loads(d["preferred_drainage"])
                d["seasons"] = json.loads(d["seasons"])
                d["varieties"] = json.loads(d["varieties"])
                result.append(d)
            return result

    def get_crop_requirements(self, crop_key: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if crop_key:
                rows = conn.execute("SELECT * FROM crop_requirements WHERE crop_key = ? ORDER BY season", (crop_key,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM crop_requirements ORDER BY crop_key, season").fetchall()
            return [dict(r) for r in rows]

    def add_or_update_crop_requirement(self, data: Dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO crop_requirements (
                    crop_key, region, season, variety, growth_stage,
                    required_n_kg_ha, required_p2o5_kg_ha, required_k2o_kg_ha,
                    target_yield_q_ha, source_name, publication_year
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["crop_key"], data["region"], data["season"], data["variety"],
                    data["growth_stage"], float(data["required_n_kg_ha"]),
                    float(data["required_p2o5_kg_ha"]), float(data["required_k2o_kg_ha"]),
                    float(data.get("target_yield_q_ha", 0)), data["source_name"], int(data["publication_year"]),
                ),
            )

    def get_fertilizers(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM fertilizers ORDER BY fertilizer_id").fetchall()]

    # ---------------- Recommendations, Fertilizer, Weather, Disease, Guides ----------------
    def save_crop_recommendation(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO recommendations (
                    farmer_id, land_id, soil_test_id, top1_crop, top1_score,
                    top2_crop, top2_score, top3_crop, top3_score, selected_crop,
                    suitability_grade, inputs_json, explanation, model_type, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["farmer_id"], data["land_id"], data.get("soil_test_id"),
                    data["top1_crop"], float(data["top1_score"]),
                    data.get("top2_crop"), data.get("top2_score"),
                    data.get("top3_crop"), data.get("top3_score"),
                    data.get("selected_crop"), data.get("suitability_grade", ""),
                    json.dumps(data["inputs"]), data["explanation"], data["model_type"],
                    int(data.get("is_demo", 0)),
                ),
            )
            rec_id = cur.lastrowid
        self.log_history(data["farmer_id"], data["land_id"], "ML Crop Recommendation", "PREDICT", f"Top recommendation: {data['top1_crop']} ({data['top1_score']:.1f}%)", str(rec_id), int(data.get("is_demo", 0)))
        return int(rec_id)

    def update_selected_crop_for_rec(self, rec_id: int, selected_crop: str) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE recommendations SET selected_crop = ? WHERE rec_id = ?", (selected_crop, rec_id))

    def get_recommendations(self, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute("SELECT * FROM recommendations WHERE farmer_id = ? ORDER BY created_at DESC", (farmer_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM recommendations ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def save_fertilizer_recommendation(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO fertilizer_recommendations (
                    farmer_id, land_id, soil_test_id, crop_key, region, season, variety, growth_stage,
                    land_area_ha, target_n_kg_ha, target_p2o5_kg_ha, target_k2o_kg_ha,
                    adj_n_kg_ha, adj_p2o5_kg_ha, adj_k2o_kg_ha,
                    dap_kg_ha, n_from_dap_kg_ha, urea_kg_ha, mop_kg_ha,
                    total_dap_kg, total_urea_kg, total_mop_kg,
                    needs_review, warning_message, split_schedule_json, source_reference, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["farmer_id"], data["land_id"], data.get("soil_test_id"),
                    data["crop_key"], data["region"], data["season"], data["variety"], data["growth_stage"],
                    data["land_area_ha"], data["target_n_kg_ha"], data["target_p2o5_kg_ha"], data["target_k2o_kg_ha"],
                    data["adj_n_kg_ha"], data["adj_p2o5_kg_ha"], data["adj_k2o_kg_ha"],
                    data["dap_kg_ha"], data["n_from_dap_kg_ha"], data["urea_kg_ha"], data["mop_kg_ha"],
                    data["total_dap_kg"], data["total_urea_kg"], data["total_mop_kg"],
                    int(data["needs_review"]), data["warning_message"],
                    json.dumps(data["split_schedule"]), data["source_reference"], int(data.get("is_demo", 0)),
                ),
            )
            fid = cur.lastrowid
        self.log_history(data["farmer_id"], data["land_id"], "Precision Fertilizer", "CALCULATE", f"Calculated fertilizer plan for {data['crop_key']} ({data['land_area_ha']:.2f} ha)", str(fid), int(data.get("is_demo", 0)))
        return int(fid)

    def get_fertilizer_recommendations(self, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute("SELECT * FROM fertilizer_recommendations WHERE farmer_id = ? ORDER BY created_at DESC", (farmer_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM fertilizer_recommendations ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def save_weather_record(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO weather_records (
                    location_name, latitude, longitude, temperature_c, humidity_pct,
                    rainfall_mm, wind_kmh, forecast_summary, data_source_type, provider_name, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, datetime('now')))
                """,
                (
                    data["location_name"], data.get("latitude"), data.get("longitude"),
                    float(data["temperature_c"]), float(data["humidity_pct"]), float(data["rainfall_mm"]),
                    float(data.get("wind_kmh", 0)), data.get("forecast_summary", ""),
                    data["data_source_type"], data.get("provider_name", "Open-Meteo"),
                    data.get("recorded_at"),
                ),
            )
            return int(cur.lastrowid)

    def get_latest_weather(self) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM weather_records ORDER BY weather_id DESC LIMIT 1").fetchone()
            return dict(row) if row else None

    def get_weather_history(self, limit: int = 15) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM weather_records ORDER BY weather_id DESC LIMIT ?", (limit,)).fetchall()]

    def save_disease_risk(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO disease_risk_predictions (
                    farmer_id, land_id, crop_key, temperature_c, humidity_pct, rainfall_mm,
                    growth_stage, previous_occurrence, risk_level, confidence_pct,
                    contributing_factors_json, possible_diseases_json, preventive_actions_json,
                    data_source, model_note, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.get("farmer_id"), data.get("land_id"), data["crop_key"],
                    float(data["temperature_c"]), float(data["humidity_pct"]), float(data["rainfall_mm"]),
                    data["growth_stage"], int(data.get("previous_occurrence", 0)),
                    data["risk_level"], float(data["confidence_pct"]),
                    json.dumps(data["contributing_factors"]), json.dumps(data["possible_diseases"]),
                    json.dumps(data["preventive_actions"]), data["data_source"],
                    data["model_note"], int(data.get("is_demo", 0)),
                ),
            )
            rid = cur.lastrowid
        self.log_history(data.get("farmer_id"), data.get("land_id"), "Disease Risk", "PREDICT", f"{data['crop_key']} disease risk: {data['risk_level']}", str(rid))
        return int(rid)

    def get_disease_risks(self, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute("SELECT * FROM disease_risk_predictions WHERE farmer_id = ? ORDER BY created_at DESC", (farmer_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM disease_risk_predictions ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def save_disease_image_prediction(self, data: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO disease_image_predictions (
                    farmer_id, land_id, image_path, predicted_crop, predicted_disease,
                    class_label, confidence_pct, health_status, model_mode, screening_note, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.get("farmer_id"), data.get("land_id"), data["image_path"],
                    data["predicted_crop"], data["predicted_disease"], data["class_label"],
                    float(data["confidence_pct"]), data["health_status"],
                    data["model_mode"], data["screening_note"], int(data.get("is_demo", 0)),
                ),
            )
            pid = cur.lastrowid
        self.log_history(data.get("farmer_id"), data.get("land_id"), "CNN Disease Detection", "SCAN", f"Leaf scan: {data['predicted_disease']} ({data['confidence_pct']:.1f}%)", str(pid))
        return int(pid)

    def get_disease_image_predictions(self, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute("SELECT * FROM disease_image_predictions WHERE farmer_id = ? ORDER BY created_at DESC", (farmer_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM disease_image_predictions ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def get_disease_info(self, class_label: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM disease_records WHERE class_label = ?", (class_label,)).fetchone()
            return dict(row) if row else None

    def get_all_diseases(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM disease_records ORDER BY crop_key, disease_name_en").fetchall()]

    def get_cultivation_guide(self, crop_key: str) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM cultivation_guides WHERE crop_key = ? ORDER BY stage_number", (crop_key,)).fetchall()]

    def get_cultivation_progress(self, farmer_id: str, land_id: str, crop_key: str) -> Dict[int, bool]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT stage_number, completed FROM cultivation_progress WHERE farmer_id = ? AND land_id = ? AND crop_key = ?",
                (farmer_id, land_id, crop_key),
            ).fetchall()
            return {int(r["stage_number"]): bool(r["completed"]) for r in rows}

    def set_cultivation_stage_done(self, farmer_id: str, land_id: str, crop_key: str, stage_number: int, completed: bool) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO cultivation_progress (farmer_id, land_id, crop_key, stage_number, completed, completed_at)
                VALUES (?, ?, ?, ?, ?, CASE WHEN ? = 1 THEN datetime('now') ELSE NULL END)
                ON CONFLICT(farmer_id, land_id, crop_key, stage_number)
                DO UPDATE SET completed = excluded.completed, completed_at = excluded.completed_at
                """,
                (farmer_id, land_id, crop_key, stage_number, int(completed), int(completed)),
            )

    # ---------------- History & Stats & Backup ----------------
    def log_history(
        self,
        farmer_id: Optional[str],
        land_id: Optional[str],
        module_name: str,
        action_type: str,
        summary_text: str,
        reference_id: str = "",
        is_demo: int = 0,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO application_history (farmer_id, land_id, module_name, action_type, summary_text, reference_id, is_demo)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (farmer_id, land_id, module_name, action_type, summary_text, reference_id, is_demo),
            )

    def get_history(self, farmer_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if farmer_id:
                rows = conn.execute(
                    "SELECT * FROM application_history WHERE farmer_id = ? ORDER BY history_id DESC LIMIT ?",
                    (farmer_id, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM application_history ORDER BY history_id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def get_dashboard_counts(self) -> Dict[str, Any]:
        with self.connect() as conn:
            def _cnt(tbl: str, extra: str = "") -> Dict[str, int]:
                total = conn.execute(f"SELECT COUNT(*) FROM {tbl} {extra}").fetchone()[0]
                has_demo = conn.execute(f"PRAGMA table_info({tbl})").fetchall()
                demo_cnt = 0
                if any(col["name"] == "is_demo" for col in has_demo):
                    cond = "AND is_demo = 1" if extra else "WHERE is_demo = 1"
                    demo_cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl} {extra} {cond}").fetchone()[0]
                return {"total": total, "demo": demo_cnt, "real": total - demo_cnt}

            high_med_risk = conn.execute(
                "SELECT COUNT(*) FROM disease_risk_predictions WHERE risk_level IN ('High', 'Medium')"
            ).fetchone()[0]
            diseased_scans = conn.execute(
                "SELECT COUNT(*) FROM disease_image_predictions WHERE health_status != 'Healthy'"
            ).fetchone()[0]
            return {
                "farmers": _cnt("farmers"),
                "lands": _cnt("lands"),
                "soil_tests": _cnt("soil_tests"),
                "recommendations": _cnt("recommendations"),
                "fertilizer_plans": _cnt("fertilizer_recommendations"),
                "disease_alerts": high_med_risk + diseased_scans,
            }

    def backup_database(self, dest_path: Path | str) -> Path:
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as src_conn:
            dst_conn = sqlite3.connect(str(dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        return dest
