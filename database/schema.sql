-- AgriPilot SQLite Database Schema
-- Supports full end-to-end connected agricultural workflow

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    mobile_number TEXT UNIQUE NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'en',
    is_active INTEGER NOT NULL DEFAULT 1,
    password_salt TEXT,
    password_hash TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS otp_verifications (
    otp_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    contact_type TEXT NOT NULL CHECK (contact_type IN ('email', 'sms')),
    contact_value TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('register', 'login')),
    otp_salt TEXT NOT NULL,
    otp_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    resend_available_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    revoked_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS farmers (
    farmer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    mobile_number TEXT NOT NULL,
    village TEXT NOT NULL,
    district TEXT NOT NULL,
    state TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'en',
    experience_years INTEGER NOT NULL DEFAULT 0 CHECK (experience_years >= 0),
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS lands (
    land_id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    land_area REAL NOT NULL CHECK (land_area > 0),
    area_unit TEXT NOT NULL DEFAULT 'hectare',
    area_hectares REAL NOT NULL CHECK (area_hectares > 0),
    village_location TEXT NOT NULL,
    soil_type TEXT NOT NULL,
    irrigation_available INTEGER NOT NULL DEFAULT 1,
    water_source TEXT NOT NULL DEFAULT 'Borewell',
    previous_crop TEXT DEFAULT '',
    ownership_info TEXT DEFAULT 'Owned',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS soil_tests (
    test_id INTEGER PRIMARY KEY AUTOINCREMENT,
    land_id TEXT NOT NULL,
    farmer_id TEXT NOT NULL,
    ph REAL NOT NULL CHECK (ph >= 0 AND ph <= 14),
    ec REAL NOT NULL CHECK (ec >= 0),
    nitrogen REAL NOT NULL CHECK (nitrogen >= 0),
    phosphorus REAL NOT NULL CHECK (phosphorus >= 0),
    potassium REAL NOT NULL CHECK (potassium >= 0),
    organic_carbon REAL NOT NULL CHECK (organic_carbon >= 0),
    soil_texture TEXT NOT NULL,
    soil_depth_cm REAL NOT NULL DEFAULT 60 CHECK (soil_depth_cm > 0),
    drainage TEXT NOT NULL DEFAULT 'Well Drained',
    sulphur REAL,
    zinc REAL,
    boron REAL,
    iron REAL,
    test_date TEXT NOT NULL,
    lab_name TEXT NOT NULL DEFAULT 'District Soil Testing Lab',
    test_method_note TEXT DEFAULT 'Standard ICAR/STCR Lab Protocol (1:2.5 pH, Walkley-Black OC, Olsen/Bray P)',
    report_attachment_path TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (land_id) REFERENCES lands(land_id) ON DELETE CASCADE,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS crops (
    crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_key TEXT UNIQUE NOT NULL,
    name_en TEXT NOT NULL,
    name_te TEXT NOT NULL,
    scientific_name TEXT NOT NULL,
    category TEXT NOT NULL,
    seasons TEXT NOT NULL,
    duration_days INTEGER NOT NULL,
    image_path TEXT NOT NULL,
    summary_en TEXT NOT NULL,
    summary_te TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS crop_suitability_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_key TEXT NOT NULL,
    ph_s1_min REAL NOT NULL,
    ph_s1_max REAL NOT NULL,
    ph_s2_min REAL NOT NULL,
    ph_s2_max REAL NOT NULL,
    ph_s3_min REAL NOT NULL,
    ph_s3_max REAL NOT NULL,
    ec_s1_max REAL NOT NULL,
    ec_s2_max REAL NOT NULL,
    ec_s3_max REAL NOT NULL,
    min_depth_s1 REAL NOT NULL,
    min_depth_s2 REAL NOT NULL,
    preferred_textures TEXT NOT NULL,
    preferred_drainage TEXT NOT NULL,
    temp_min REAL NOT NULL,
    temp_max REAL NOT NULL,
    rainfall_min REAL NOT NULL,
    rainfall_max REAL NOT NULL,
    water_requirement TEXT NOT NULL,
    seasons TEXT NOT NULL,
    varieties TEXT NOT NULL,
    agronomic_source TEXT NOT NULL,
    FOREIGN KEY (crop_key) REFERENCES crops(crop_key) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS crop_requirements (
    req_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_key TEXT NOT NULL,
    region TEXT NOT NULL,
    season TEXT NOT NULL,
    variety TEXT NOT NULL,
    growth_stage TEXT NOT NULL,
    required_n_kg_ha REAL NOT NULL,
    required_p2o5_kg_ha REAL NOT NULL,
    required_k2o_kg_ha REAL NOT NULL,
    target_yield_q_ha REAL DEFAULT 0,
    source_name TEXT NOT NULL,
    publication_year INTEGER NOT NULL,
    FOREIGN KEY (crop_key) REFERENCES crops(crop_key) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fertilizers (
    fertilizer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name_en TEXT UNIQUE NOT NULL,
    name_te TEXT NOT NULL,
    n_pct REAL NOT NULL DEFAULT 0,
    p2o5_pct REAL NOT NULL DEFAULT 0,
    k2o_pct REAL NOT NULL DEFAULT 0,
    bag_weight_kg REAL NOT NULL DEFAULT 50,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS fertilizer_recommendations (
    fert_rec_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT NOT NULL,
    land_id TEXT NOT NULL,
    soil_test_id INTEGER,
    crop_key TEXT NOT NULL,
    region TEXT NOT NULL,
    season TEXT NOT NULL,
    variety TEXT NOT NULL,
    growth_stage TEXT NOT NULL,
    land_area_ha REAL NOT NULL,
    target_n_kg_ha REAL NOT NULL,
    target_p2o5_kg_ha REAL NOT NULL,
    target_k2o_kg_ha REAL NOT NULL,
    adj_n_kg_ha REAL NOT NULL,
    adj_p2o5_kg_ha REAL NOT NULL,
    adj_k2o_kg_ha REAL NOT NULL,
    dap_kg_ha REAL NOT NULL,
    n_from_dap_kg_ha REAL NOT NULL,
    urea_kg_ha REAL NOT NULL,
    mop_kg_ha REAL NOT NULL,
    total_dap_kg REAL NOT NULL,
    total_urea_kg REAL NOT NULL,
    total_mop_kg REAL NOT NULL,
    needs_review INTEGER NOT NULL DEFAULT 0,
    warning_message TEXT DEFAULT '',
    split_schedule_json TEXT NOT NULL,
    source_reference TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id) ON DELETE CASCADE,
    FOREIGN KEY (land_id) REFERENCES lands(land_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS weather_records (
    weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
    location_name TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    temperature_c REAL NOT NULL,
    humidity_pct REAL NOT NULL,
    rainfall_mm REAL NOT NULL,
    wind_kmh REAL DEFAULT 0,
    forecast_summary TEXT DEFAULT '',
    data_source_type TEXT NOT NULL CHECK (data_source_type IN ('Live', 'Forecast', 'Historical', 'Manual Entry')),
    provider_name TEXT NOT NULL DEFAULT 'Open-Meteo / Manual',
    recorded_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS disease_records (
    disease_id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_label TEXT UNIQUE NOT NULL,
    crop_key TEXT NOT NULL,
    disease_name_en TEXT NOT NULL,
    disease_name_te TEXT NOT NULL,
    is_healthy INTEGER NOT NULL DEFAULT 0,
    pathogen_type TEXT NOT NULL DEFAULT '',
    symptoms_en TEXT NOT NULL,
    symptoms_te TEXT NOT NULL,
    next_steps_en TEXT NOT NULL,
    next_steps_te TEXT NOT NULL,
    prevention_en TEXT NOT NULL,
    prevention_te TEXT NOT NULL,
    favorable_conditions TEXT NOT NULL,
    reference_source TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS disease_risk_predictions (
    risk_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT,
    land_id TEXT,
    crop_key TEXT NOT NULL,
    temperature_c REAL NOT NULL,
    humidity_pct REAL NOT NULL,
    rainfall_mm REAL NOT NULL,
    growth_stage TEXT NOT NULL,
    previous_occurrence INTEGER NOT NULL DEFAULT 0,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('Low', 'Medium', 'High')),
    confidence_pct REAL NOT NULL,
    contributing_factors_json TEXT NOT NULL,
    possible_diseases_json TEXT NOT NULL,
    preventive_actions_json TEXT NOT NULL,
    data_source TEXT NOT NULL,
    model_note TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS disease_image_predictions (
    image_pred_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT,
    land_id TEXT,
    image_path TEXT NOT NULL,
    predicted_crop TEXT NOT NULL,
    predicted_disease TEXT NOT NULL,
    class_label TEXT NOT NULL,
    confidence_pct REAL NOT NULL,
    health_status TEXT NOT NULL,
    model_mode TEXT NOT NULL,
    screening_note TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cultivation_guides (
    guide_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_key TEXT NOT NULL,
    stage_number INTEGER NOT NULL,
    stage_key TEXT NOT NULL,
    stage_name_en TEXT NOT NULL,
    stage_name_te TEXT NOT NULL,
    activity_en TEXT NOT NULL,
    activity_te TEXT NOT NULL,
    timing_en TEXT NOT NULL,
    timing_te TEXT NOT NULL,
    precautions_en TEXT NOT NULL,
    precautions_te TEXT NOT NULL,
    crop_instructions_en TEXT NOT NULL,
    crop_instructions_te TEXT NOT NULL,
    image_path TEXT DEFAULT '',
    FOREIGN KEY (crop_key) REFERENCES crops(crop_key) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    rec_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT NOT NULL,
    land_id TEXT NOT NULL,
    soil_test_id INTEGER,
    top1_crop TEXT NOT NULL,
    top1_score REAL NOT NULL,
    top2_crop TEXT,
    top2_score REAL,
    top3_crop TEXT,
    top3_score REAL,
    selected_crop TEXT,
    suitability_grade TEXT DEFAULT '',
    inputs_json TEXT NOT NULL,
    explanation TEXT NOT NULL,
    model_type TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id) ON DELETE CASCADE,
    FOREIGN KEY (land_id) REFERENCES lands(land_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS application_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT,
    land_id TEXT,
    module_name TEXT NOT NULL,
    action_type TEXT NOT NULL,
    summary_text TEXT NOT NULL,
    reference_id TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cultivation_progress (
    progress_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id TEXT NOT NULL,
    land_id TEXT NOT NULL,
    crop_key TEXT NOT NULL,
    stage_number INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    UNIQUE(farmer_id, land_id, crop_key, stage_number)
);
