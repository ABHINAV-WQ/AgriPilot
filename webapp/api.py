"""Unified cross-platform FastAPI backend for the installable Agripilot PWA.

Reuses the existing AgriPilot Python core (SQLite, ML models, MobileNetV2 CNN,
fertilizer engine, soil analyzer, weather/SoilGrids APIs, OCR helper, OTP auth,
PDF reporting, AI assistant, and all 23 translation bundles).
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.db_manager import DatabaseManager
from ml.cnn_disease_model import PlantDiseaseCNN
from ml.crop_model import CropRecommender
from ml.disease_risk_model import DiseaseRiskPredictor
from services.ai_assistant import FarmingAssistant
from services.auth_service import AuthService
from services.fertilizer_engine import calculate_fertilizer_plan, convert_to_hectares
from services.languages import LANGUAGES
from services.local_config import load_local_env
from services.report_service import generate_farmer_pdf_report
from services.soil_analyzer import analyze_soil_health, evaluate_land_suitability
from services.soil_ocr import extract_soil_report_draft, ocr_capabilities
from services.soilgrids_service import fetch_soilgrids_reference
from services.weather_service import (
    fetch_nasa_power_history,
    fetch_open_meteo_weather,
    resolve_coordinates,
)

load_local_env()

STATIC_DIR = Path(__file__).resolve().parent / "static"
TRANSLATIONS_DIR = ROOT / "translations"
MODELS_DIR = ROOT / "models"
SESSION_COOKIE = "agripilot_session"
SESSION_LIFETIME = timedelta(days=30)
SESSION_MAX_AGE = int(SESSION_LIFETIME.total_seconds())
PUBLIC_API_PATHS = {
    "/api/health",
    "/api/languages",
    "/api/auth/status",
    "/api/auth/demo-login",
    "/api/auth/register",
    "/api/auth/request-otp",
    "/api/auth/verify-otp",
    # Public free farming tools (no login wall required)
    "/api/dashboard",
    "/api/crops",
    "/api/crop-recommend",
    "/api/fertilizer",
    "/api/weather/latest",
    "/api/weather/history",
    "/api/weather/live",
    "/api/weather/nasa-power",
    "/api/soilgrids",
    "/api/soil-ocr",
    "/api/disease-risk",
    "/api/disease-scan",
    "/api/assistant",
}


def is_demo_mode() -> bool:
    return (
        os.getenv("AGRIPILOT_DEMO_MODE", "0").strip().lower()
        in {"1", "true", "yes", "on"}
        and not AuthService.is_production()
    )

app = FastAPI(
    title="Agripilot",
    version="1.0.0",
    description="Cross-platform intelligent farming app powered by AgriPilot ML & APIs.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lazily initialized shared services (so startup stays fast & tests can swap DB)
_db: Optional[DatabaseManager] = None
_crop_rec: Optional[CropRecommender] = None
_risk_pred: Optional[DiseaseRiskPredictor] = None
_cnn: Optional[PlantDiseaseCNN] = None


def get_db() -> DatabaseManager:
    global _db
    if _db is None:
        db_override = os.getenv("AGRIPILOT_DB_PATH")
        _db = DatabaseManager(db_path=Path(db_override)) if db_override else DatabaseManager()
    return _db


def _temporary_download(path: Path, filename: str, media_type: str) -> Response:
    try:
        content = path.read_bytes()
    finally:
        path.unlink(missing_ok=True)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def get_crop_recommender() -> CropRecommender:
    global _crop_rec
    if _crop_rec is None:
        _crop_rec = CropRecommender()
    return _crop_rec


def get_risk_predictor() -> DiseaseRiskPredictor:
    global _risk_pred
    if _risk_pred is None:
        _risk_pred = DiseaseRiskPredictor()
    return _risk_pred


def get_cnn() -> PlantDiseaseCNN:
    global _cnn
    if _cnn is None:
        _cnn = PlantDiseaseCNN()
    return _cnn


def _session_account(session_id: str) -> Optional[Dict[str, Any]]:
    with get_db().connect() as conn:
        row = conn.execute(
            """SELECT u.user_id, u.username, u.full_name, u.email, u.preferred_language,
                      s.expires_at
               FROM sessions s
               JOIN users u ON u.user_id = s.user_id
               WHERE s.session_id = ? AND s.revoked_at IS NULL AND u.is_active = 1""",
            (session_id,),
        ).fetchone()
    if not row:
        return None
    try:
        expires_at = datetime.fromisoformat(row["expires_at"])
    except (TypeError, ValueError):
        return None
    if expires_at.tzinfo is not None:
        expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
    if expires_at <= datetime.now(timezone.utc).replace(tzinfo=None):
        return None
    account = dict(row)
    account.pop("expires_at", None)
    return account


@app.middleware("http")
async def require_web_session(request: Request, call_next):
    path = request.url.path
    is_public = (
        path in PUBLIC_API_PATHS
        or path.startswith("/api/translations/")
        or path.startswith("/api/cultivation/")
    )
    session_id = request.cookies.get(SESSION_COOKIE)
    account = _session_account(session_id) if session_id else None
    request.state.account = account
    if path.startswith("/api/") and not is_public and not account:
        return JSONResponse(
            status_code=401,
            content={"detail": "Sign in to access private AgriPilot farm records."},
            headers={"Cache-Control": "no-store"},
        )
    response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _read_json_if_exists(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---- Pydantic Request Models ----


class FarmerIn(BaseModel):
    farmer_id: Optional[str] = None
    full_name: str
    mobile_number: str
    village: str
    district: str
    state: str
    preferred_language: str = "en"
    experience_years: int = 0


class LandIn(BaseModel):
    land_id: Optional[str] = None
    farmer_id: str
    land_area: float = Field(..., gt=0)
    area_unit: str = "acre"
    village_location: str
    soil_type: str = "Loam"
    irrigation_available: int = 1
    water_source: str = "Borewell"
    previous_crop: str = ""
    ownership_info: str = "Owned"


class SoilTestIn(BaseModel):
    land_id: str
    ph: float = Field(..., ge=0, le=14)
    ec: float = Field(..., ge=0)
    nitrogen: float = Field(..., ge=0)
    phosphorus: float = Field(..., ge=0)
    potassium: float = Field(..., ge=0)
    organic_carbon: float = Field(..., ge=0)
    soil_texture: str = "Clay Loam"
    soil_depth_cm: float = Field(75.0, gt=0)
    drainage: str = "Well Drained"
    sulphur: Optional[float] = None
    zinc: Optional[float] = None
    boron: Optional[float] = None
    iron: Optional[float] = None
    test_date: Optional[str] = None
    lab_name: str = "District Soil Testing Lab"


class SuitabilityIn(BaseModel):
    land_id: str
    soil_test_id: int
    season: str = "Kharif"


class CultivationProgressIn(BaseModel):
    farmer_id: str
    land_id: str
    crop_key: str
    stage_number: int = Field(..., ge=1, le=11)
    completed: bool


class CropRecommendIn(BaseModel):
    N: float
    P: float
    K: float
    temperature: float
    humidity: float
    ph: float
    rainfall: float
    season: str = "Kharif"
    farmer_id: Optional[str] = None
    land_id: Optional[str] = None
    soil_test_id: Optional[int] = None


class FertilizerIn(BaseModel):
    crop_key: str
    soil_n: float
    soil_p: float
    soil_k: float
    land_area: float = Field(..., gt=0)
    area_unit: str = "hectare"
    growth_stage: str = "Full Season Plan"
    target_yield_q_ha: Optional[float] = None
    farmer_id: Optional[str] = None
    land_id: Optional[str] = None
    soil_test_id: Optional[int] = None


class WeatherManualIn(BaseModel):
    location_name: str
    temperature_c: float
    humidity_pct: float
    rainfall_mm: float
    wind_kmh: float = 0.0
    data_source_type: str = "Manual Entry"


class WeatherLiveIn(BaseModel):
    location_name: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class DiseaseRiskIn(BaseModel):
    crop_key: str
    temperature: float
    humidity: float
    rainfall: float
    growth_stage: str = "Vegetative"
    previous_occurrence: bool = False
    data_source: str = "Manual Entry"
    farmer_id: Optional[str] = None
    land_id: Optional[str] = None


class AssistantIn(BaseModel):
    question: str
    farmer_id: Optional[str] = None
    land_id: Optional[str] = None
    soil_test_id: Optional[int] = None
    selected_crop_key: Optional[str] = None
    use_external_ai: bool = False


class RegisterIn(BaseModel):
    username: str
    full_name: str
    email: str
    mobile: str
    preferred_language: str = "en"
    registration_key: Optional[str] = None


class OtpRequestIn(BaseModel):
    contact: str
    purpose: str = "login"


class OtpVerifyIn(BaseModel):
    contact: str
    purpose: str = "login"
    otp: str


# ---- System, PWA & i18n Endpoints ----


@app.get("/api/health")
def health() -> Dict[str, Any]:
    cnn_ready = (MODELS_DIR / "plant_disease_mobilenetv2.keras").exists()
    return {
        "app": "Agripilot",
        "status": "ok",
        "demo_mode": is_demo_mode(),
        "cnn_weights_present": cnn_ready,
        "ocr": ocr_capabilities(),
        "auth": AuthService.delivery_status(),
        "languages_count": len(LANGUAGES),
    }


@app.get("/api/languages")
def list_languages() -> List[Dict[str, str]]:
    items = [{"code": "en", "english": LANGUAGES["en"][0], "native": LANGUAGES["en"][1]}]
    for code, (eng, nat) in LANGUAGES.items():
        if code != "en":
            items.append({"code": code, "english": eng, "native": nat})
    return items


@app.get("/api/translations/{lang}")
def get_translations(lang: str) -> Dict[str, str]:
    en_bundle = _read_json_if_exists(TRANSLATIONS_DIR / "en.json") or {}
    if lang == "en" or lang not in LANGUAGES:
        return en_bundle
    local = _read_json_if_exists(TRANSLATIONS_DIR / f"{lang}.json") or {}
    merged = dict(en_bundle)
    merged.update(local)
    return merged


# ---- Auth / OTP Endpoints ----


@app.get("/api/auth/status")
def auth_status() -> Dict[str, Any]:
    return {
        **AuthService.delivery_status(),
        "registration_key_required": AuthService.is_production(),
        "registration_key_configured": bool(os.getenv("AGRIPILOT_REGISTRATION_KEY")),
        "demo_mode": is_demo_mode(),
    }


@app.post("/api/auth/demo-login")
def auth_demo_login(response: Response) -> Dict[str, Any]:
    if not is_demo_mode():
        raise HTTPException(
            status_code=403,
            detail="Demo login is disabled. Enable it only in local development.",
        )

    auth = AuthService(get_db())
    account = auth.find_user("demo@agripilot.local")
    if account:
        user_id = account["user_id"]
    else:
        ok, _, user_id = auth.register(
            "demo-user",
            "AgriPilot Demo User",
            "demo@agripilot.local",
            "+910000000000",
            "en",
        )
        if not ok:
            raise HTTPException(status_code=500, detail="Could not create the demonstration account.")

    session_id = auth.create_session(user_id, expires_in=SESSION_LIFETIME)
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
    )
    with get_db().connect() as conn:
        user = conn.execute(
            "SELECT user_id, username, full_name, email, preferred_language FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return {
        "ok": True,
        "message": "Demonstration workspace opened.",
        "account": dict(user),
    }


@app.post("/api/auth/register")
def auth_register(payload: RegisterIn) -> Dict[str, Any]:
    if AuthService.is_production():
        expected_key = os.getenv("AGRIPILOT_REGISTRATION_KEY")
        if not expected_key:
            raise HTTPException(
                status_code=503,
                detail="Account registration is unavailable until the server owner configures AGRIPILOT_REGISTRATION_KEY.",
            )
        if not payload.registration_key or not secrets.compare_digest(
            payload.registration_key, expected_key
        ):
            raise HTTPException(status_code=403, detail="Invalid registration key.")
    auth = AuthService(get_db())
    ok, msg, user_id = auth.register(
        payload.username, payload.full_name, payload.email, payload.mobile, payload.preferred_language
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg, "user_id": user_id}


@app.post("/api/auth/request-otp")
def auth_request_otp(payload: OtpRequestIn) -> Dict[str, Any]:
    auth = AuthService(get_db())
    contact = payload.contact.strip()
    user = auth.find_user(contact)
    if not user:
        raise HTTPException(status_code=404, detail="No account matches this email or mobile number.")
    ctype = "email" if "@" in contact else "sms"
    cval = user["email"] if ctype == "email" else user["mobile_number"]
    ok, msg, dev_otp = auth.issue_otp(user["user_id"], ctype, cval, payload.purpose)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg, "contact": cval, "dev_otp": dev_otp}


@app.post("/api/auth/verify-otp")
def auth_verify_otp(payload: OtpVerifyIn, response: Response) -> Dict[str, Any]:
    auth = AuthService(get_db())
    ok, msg, user_id = auth.verify_otp(
        payload.contact.strip(), payload.purpose, payload.otp, create_session=False
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    if user_id is not None:
        session_id = auth.create_session(user_id, expires_in=SESSION_LIFETIME)
        response.set_cookie(
            SESSION_COOKIE,
            session_id,
            max_age=SESSION_MAX_AGE,
            httponly=True,
            secure=AuthService.is_production(),
            samesite="lax",
            path="/",
        )
    with get_db().connect() as conn:
        user = conn.execute("SELECT user_id, username, full_name, email, preferred_language FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return {"ok": True, "message": msg, "account": dict(user) if user else None}


@app.get("/api/auth/me")
def auth_me(request: Request) -> Dict[str, Any]:
    return {"account": request.state.account}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response) -> Dict[str, bool]:
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        AuthService(get_db()).revoke_session(session_id)
    response.delete_cookie(
        SESSION_COOKIE,
        httponly=True,
        secure=AuthService.is_production(),
        samesite="lax",
        path="/",
    )
    return {"ok": True}


# ---- Dashboard & Reference Endpoints ----


@app.get("/api/dashboard")
def dashboard() -> Dict[str, Any]:
    db = get_db()
    crop_m = _read_json_if_exists(MODELS_DIR / "crop_model_metrics.json") or {}
    risk_m = _read_json_if_exists(MODELS_DIR / "disease_risk_metrics.json") or {}
    cnn_m = _read_json_if_exists(MODELS_DIR / "cnn_disease_metrics.json") or {}
    return {
        "counts": db.get_dashboard_counts(),
        "latest_weather": db.get_latest_weather(),
        "history": db.get_history(limit=12),
        "models": {
            "crop": {
                "dataset": crop_m.get("dataset_file"),
                "accuracy": crop_m.get("accuracy"),
                "cv": crop_m.get("cross_validation"),
                "is_regional_validated": crop_m.get("is_regional_validated", False),
            },
            "disease_risk": {
                "dataset": risk_m.get("dataset_file"),
                "accuracy": risk_m.get("accuracy"),
                "is_synthetic_demo": risk_m.get("is_synthetic_demo", True),
            },
            "cnn": {
                "trained": bool(cnn_m),
                "num_classes": cnn_m.get("num_classes"),
                "test_accuracy": cnn_m.get("test_accuracy"),
                "test_top3_accuracy": cnn_m.get("test_top3_accuracy"),
                "test_f1_macro": cnn_m.get("test_f1_macro"),
            },
        },
    }


@app.get("/api/crops")
def get_crops() -> List[Dict[str, Any]]:
    return get_db().get_crops()


@app.get("/api/history")
def get_history(farmer_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    return get_db().get_history(farmer_id=farmer_id, limit=max(1, min(limit, 200)))


@app.get("/api/diseases")
def list_disease_reference() -> List[Dict[str, Any]]:
    return get_db().get_all_diseases()


@app.get("/api/cultivation/progress")
def get_cultivation_progress(farmer_id: str, land_id: str, crop_key: str) -> Dict[int, bool]:
    db = get_db()
    land = db.get_land(land_id)
    if not land or land["farmer_id"] != farmer_id:
        raise HTTPException(status_code=404, detail="Farmer or land parcel not found.")
    if not db.get_cultivation_guide(crop_key.lower()):
        raise HTTPException(status_code=404, detail="Cultivation guide not found for this crop.")
    return db.get_cultivation_progress(farmer_id, land_id, crop_key.lower())


@app.post("/api/cultivation/progress")
def save_cultivation_progress(payload: CultivationProgressIn) -> Dict[str, bool]:
    db = get_db()
    land = db.get_land(payload.land_id)
    if not land or land["farmer_id"] != payload.farmer_id:
        raise HTTPException(status_code=404, detail="Farmer or land parcel not found.")
    guide = db.get_cultivation_guide(payload.crop_key.lower())
    if not any(stage["stage_number"] == payload.stage_number for stage in guide):
        raise HTTPException(status_code=404, detail="Cultivation stage not found.")
    db.set_cultivation_stage_done(
        payload.farmer_id,
        payload.land_id,
        payload.crop_key.lower(),
        payload.stage_number,
        payload.completed,
    )
    return {"ok": True}


@app.get("/api/cultivation/{crop_key}")
def get_cultivation(crop_key: str) -> List[Dict[str, Any]]:
    return get_db().get_cultivation_guide(crop_key.lower())


# ---- Farmers, Lands & Soil Tests ----


@app.get("/api/farmers")
def list_farmers(search: str = "") -> List[Dict[str, Any]]:
    return get_db().get_farmers(search)


@app.post("/api/farmers")
def create_farmer(payload: FarmerIn) -> Dict[str, Any]:
    fid = (payload.farmer_id or f"FRM-{uuid.uuid4().hex[:6].upper()}").strip()
    data = payload.model_dump()
    data["farmer_id"] = fid
    data["is_demo"] = 0
    get_db().add_farmer(data)
    return {"ok": True, "farmer_id": fid}


@app.delete("/api/farmers/{farmer_id}")
def delete_farmer(farmer_id: str) -> Dict[str, Any]:
    get_db().delete_farmer(farmer_id)
    return {"ok": True}


@app.get("/api/lands")
def list_lands(farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return get_db().get_lands(farmer_id)


@app.post("/api/lands")
def create_land(payload: LandIn) -> Dict[str, Any]:
    lid = (payload.land_id or f"LND-{uuid.uuid4().hex[:6].upper()}").strip()
    data = payload.model_dump()
    data["land_id"] = lid
    data["area_hectares"] = convert_to_hectares(payload.land_area, payload.area_unit)
    data["is_demo"] = 0
    get_db().add_land(data)
    return {"ok": True, "land_id": lid, "area_hectares": data["area_hectares"]}


@app.delete("/api/lands/{land_id}")
def delete_land(land_id: str) -> Dict[str, Any]:
    get_db().delete_land(land_id)
    return {"ok": True}


@app.get("/api/soil-tests")
def list_soil_tests(land_id: Optional[str] = None, farmer_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return get_db().get_soil_tests(land_id=land_id, farmer_id=farmer_id)


@app.post("/api/soil-tests")
def create_soil_test(payload: SoilTestIn) -> Dict[str, Any]:
    db = get_db()
    land = db.get_land(payload.land_id)
    if not land:
        raise HTTPException(status_code=404, detail="Land parcel not found.")
    data = payload.model_dump()
    data["farmer_id"] = land["farmer_id"]
    data["test_date"] = data["test_date"] or datetime.now().strftime("%Y-%m-%d")
    data["is_demo"] = 0
    test_id = db.add_soil_test(data)
    return {"ok": True, "test_id": test_id}


@app.post("/api/soil-ocr")
async def soil_ocr_upload(file: UploadFile = File(...)) -> Dict[str, Any]:
    suffix = Path(file.filename or "report.png").suffix.lower() or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = Path(tmp.name)
    try:
        return extract_soil_report_draft(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/api/soil-analysis/{test_id}")
def soil_analysis(test_id: int, crop_key: Optional[str] = None) -> Dict[str, Any]:
    db = get_db()
    test = db.get_soil_test(test_id)
    if not test:
        raise HTTPException(status_code=404, detail="Soil test not found.")
    crop_rule = None
    if crop_key:
        crop_rule = next((r for r in db.get_suitability_rules() if r["crop_key"] == crop_key.lower()), None)
    return analyze_soil_health(test, crop_rule=crop_rule)


@app.post("/api/suitability")
def suitability(payload: SuitabilityIn) -> List[Dict[str, Any]]:
    db = get_db()
    land = db.get_land(payload.land_id)
    test = db.get_soil_test(payload.soil_test_id)
    if not land or not test or test["land_id"] != payload.land_id:
        raise HTTPException(status_code=404, detail="Land or matching soil test not found.")
    return evaluate_land_suitability(
        land, test, db.get_latest_weather(), payload.season, db.get_suitability_rules()
    )


# ---- ML Recommendations & Fertilizer ----


@app.post("/api/crop-recommend")
def crop_recommend(payload: CropRecommendIn, request: Request) -> Dict[str, Any]:
    db = get_db()
    catalog = {c["crop_key"]: c for c in db.get_crops()}
    res = get_crop_recommender().predict_top3(payload.model_dump(), catalog)
    metrics = get_crop_recommender().get_metrics()
    if getattr(request.state, "account", None) and payload.farmer_id and payload.land_id and res["suggestions"]:
        s = res["suggestions"]
        db.save_crop_recommendation({
            "farmer_id": payload.farmer_id,
            "land_id": payload.land_id,
            "soil_test_id": payload.soil_test_id,
            "top1_crop": s[0]["crop_key"],
            "top1_score": s[0]["score_pct"],
            "top2_crop": s[1]["crop_key"] if len(s) > 1 else None,
            "top2_score": s[1]["score_pct"] if len(s) > 1 else None,
            "top3_crop": s[2]["crop_key"] if len(s) > 2 else None,
            "top3_score": s[2]["score_pct"] if len(s) > 2 else None,
            "selected_crop": s[0]["crop_key"],
            "inputs": res["inputs"],
            "explanation": s[0]["reason"],
            "model_type": "RandomForest (Agripilot App)",
            "is_demo": 0,
        })
    res["metrics_summary"] = {
        "dataset_file": metrics.get("dataset_file"),
        "accuracy": metrics.get("accuracy"),
        "cross_validation": metrics.get("cross_validation"),
        "noise_robustness": metrics.get("noise_robustness"),
        "validation_scope": metrics.get("validation_scope"),
    }
    return res


@app.post("/api/fertilizer")
def fertilizer_plan(payload: FertilizerIn, request: Request) -> Dict[str, Any]:
    db = get_db()
    reqs = db.get_crop_requirements(payload.crop_key.lower())
    if not reqs:
        raise HTTPException(status_code=404, detail=f"No fertilizer requirement profile for '{payload.crop_key}'.")
    area_ha = convert_to_hectares(payload.land_area, payload.area_unit)
    plan = calculate_fertilizer_plan(
        reqs[0],
        soil_n=payload.soil_n,
        soil_p=payload.soil_p,
        soil_k=payload.soil_k,
        land_area_ha=area_ha,
        growth_stage=payload.growth_stage,
        target_yield_q_ha=payload.target_yield_q_ha,
    )
    if getattr(request.state, "account", None) and payload.farmer_id and payload.land_id:
        db.save_fertilizer_recommendation({
            "farmer_id": payload.farmer_id,
            "land_id": payload.land_id,
            "soil_test_id": payload.soil_test_id,
            **plan,
            "is_demo": 0,
        })
    return plan


# ---- Weather & SoilGrids Public APIs ----


@app.get("/api/weather/latest")
def weather_latest() -> Optional[Dict[str, Any]]:
    return get_db().get_latest_weather()


@app.get("/api/weather/history")
def weather_history(limit: int = 15) -> List[Dict[str, Any]]:
    return get_db().get_weather_history(limit)


@app.post("/api/weather/manual")
def weather_manual(payload: WeatherManualIn) -> Dict[str, Any]:
    wid = get_db().save_weather_record({
        **payload.model_dump(),
        "forecast_summary": f"{payload.data_source_type} weather entry",
        "provider_name": "Agripilot App Entry",
    })
    return {"ok": True, "weather_id": wid}


@app.post("/api/weather/live")
def weather_live(payload: WeatherLiveIn) -> Dict[str, Any]:
    try:
        res = fetch_open_meteo_weather(payload.location_name, payload.latitude, payload.longitude)
        wid = get_db().save_weather_record(res)
        res["weather_id"] = wid
        return res
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/weather/nasa-power")
def weather_nasa(location: str = "Guntur", latitude: Optional[float] = None, longitude: Optional[float] = None) -> Dict[str, Any]:
    try:
        if latitude is None or longitude is None:
            resolved = resolve_coordinates(location)
            if resolved is None:
                raise ValueError(f"Could not resolve coordinates for '{location}'.")
            latitude, longitude, location = resolved
        records = fetch_nasa_power_history(latitude, longitude)
        return {"location": location, "latitude": latitude, "longitude": longitude, "records": records}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/soilgrids")
def soilgrids(latitude: float, longitude: float) -> Dict[str, Any]:
    try:
        return fetch_soilgrids_reference(latitude, longitude)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# ---- Disease Risk & CNN Leaf Scanner ----


@app.post("/api/disease-risk")
def disease_risk(payload: DiseaseRiskIn, request: Request) -> Dict[str, Any]:
    db = get_db()
    crop_diseases = [d for d in db.get_all_diseases() if d["crop_key"] == payload.crop_key.lower()]
    res = get_risk_predictor().predict_risk(
        crop_key=payload.crop_key.lower(),
        temperature=payload.temperature,
        humidity=payload.humidity,
        rainfall=payload.rainfall,
        growth_stage=payload.growth_stage,
        previous_occurrence=payload.previous_occurrence,
        crop_diseases=crop_diseases,
        data_source=payload.data_source,
    )
    if getattr(request.state, "account", None) and payload.farmer_id and payload.land_id:
        db.save_disease_risk({
            "farmer_id": payload.farmer_id,
            "land_id": payload.land_id,
            **res,
            "is_demo": 0,
        })
    return res


@app.post("/api/disease-scan")
async def disease_scan(
    request: Request,
    file: UploadFile = File(...),
    crop_key: Optional[str] = Form(None),
    farmer_id: Optional[str] = Form(None),
    land_id: Optional[str] = Form(None),
) -> Dict[str, Any]:
    suffix = Path(file.filename or "leaf.jpg").suffix.lower() or ".jpg"
    if suffix not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
        raise HTTPException(status_code=400, detail="Unsupported image format.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = Path(tmp.name)
    try:
        db = get_db()
        catalog = {d["class_label"]: d for d in db.get_all_diseases()}
        res = get_cnn().predict_leaf(str(tmp_path), crop_key, catalog)
        if getattr(request.state, "account", None) and farmer_id and land_id:
            db.save_disease_image_prediction({
                "farmer_id": farmer_id,
                "land_id": land_id,
                "image_path": file.filename or "uploaded_leaf",
                "predicted_crop": res["predicted_crop"],
                "predicted_disease": res["predicted_disease"],
                "class_label": res["class_label"],
                "confidence_pct": res["confidence_pct"],
                "health_status": res["health_status"],
                "model_mode": res["model_mode"],
                "screening_note": res["screening_note"],
                "is_demo": 0,
            })
        return res
    finally:
        tmp_path.unlink(missing_ok=True)


# ---- AI Assistant & PDF Report ----


@app.post("/api/assistant")
def assistant_chat(payload: AssistantIn, request: Request) -> Dict[str, Any]:
    signed_in = bool(getattr(request.state, "account", None))
    ctx = SimpleNamespace(
        db=get_db(),
        active_farmer_id=payload.farmer_id if signed_in else None,
        active_land_id=payload.land_id if signed_in else None,
        active_soil_test_id=payload.soil_test_id if signed_in else None,
        selected_crop_key=payload.selected_crop_key,
    )
    bot = FarmingAssistant(ctx)
    local_ans = bot.answer(payload.question)
    if payload.use_external_ai:
        ok, ext_ans = bot.external_answer(payload.question, local_ans)
        return {"answer": ext_ans if ok else local_ans, "external_used": ok, "note": "" if ok else ext_ans}
    return {"answer": local_ans, "external_used": False, "note": ""}


@app.get("/api/report/pdf/{farmer_id}")
def download_pdf(farmer_id: str) -> FileResponse:
    db = get_db()
    farmer = db.get_farmer(farmer_id)
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found.")
    lands = db.get_lands(farmer_id)
    land = lands[0] if lands else None
    tests = db.get_soil_tests(land_id=land["land_id"]) if land else []
    test = tests[0] if tests else None
    crop_key = "rice"
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp_pdf = Path(tmp.name)
    generate_farmer_pdf_report(
        tmp_pdf,
        farmer=farmer,
        land=land,
        soil_test=test,
        soil_analysis=analyze_soil_health(test) if test else None,
        suitability_top=evaluate_land_suitability(land, test, db.get_latest_weather(), "Kharif", db.get_suitability_rules()) if (land and test) else [],
        crop_rec=None,
        fert_rec=None,
        disease_risk=None,
        disease_scan=None,
        cultivation_stages=db.get_cultivation_guide(crop_key),
    )
    return _temporary_download(tmp_pdf, f"Agripilot_Report_{farmer_id}.pdf", "application/pdf")


@app.get("/api/backup")
def download_database_backup() -> FileResponse:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        backup_path = Path(tmp.name)
    get_db().backup_database(backup_path)
    filename = f"Agripilot_Backup_{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    return _temporary_download(backup_path, filename, "application/octet-stream")


# ---- Static PWA Serving ----

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(
        path=str(STATIC_DIR / "manifest.webmanifest"),
        media_type="application/manifest+json",
    )


@app.get("/sw.js")
def service_worker() -> FileResponse:
    return FileResponse(
        path=str(STATIC_DIR / "sw.js"),
        media_type="application/javascript",
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(path=str(STATIC_DIR / "index.html"), media_type="text/html")
