"""Soil Health Analysis (Module 4) and Crop-Specific Land Suitability (Module 5).

Uses configurable crop-specific suitability rules and explicit ICAR/STCR soil
testing method references rather than opaque universal thresholds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


SEVERITY_COLORS = {
    "Green": "#2E7D32",
    "Yellow": "#F9A825",
    "Orange": "#EF6C00",
    "Red": "#C62828",
}


@dataclass
class SoilParameterFinding:
    parameter: str
    value_str: str
    status_color: str  # Green | Yellow | Orange | Red
    condition_label: str
    reason: str
    improvement: str
    reference: str


def analyze_soil_health(
    soil_test: Dict[str, Any],
    crop_rule: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Analyze a soil_test record against a selected crop's rules or ICAR reference."""
    findings: List[SoilParameterFinding] = []
    limitations: List[str] = []
    improvements: List[str] = []

    ph = float(soil_test["ph"])
    ec = float(soil_test["ec"])
    n_val = float(soil_test["nitrogen"])
    p_val = float(soil_test["phosphorus"])
    k_val = float(soil_test["potassium"])
    oc = float(soil_test["organic_carbon"])
    method_note = soil_test.get(
        "test_method_note",
        "ICAR Soil Testing Protocol (1:2.5 Soil:Water pH, 1:2 EC, Alkaline KMnO4 N, Olsen/Bray P, NH4OAc K, Walkley-Black OC)",
    )

    # 1. Soil pH (Crop-specific when crop_rule is provided; otherwise ICAR neutral reference)
    if crop_rule:
        crop_name = crop_rule.get("name_en", crop_rule["crop_key"])
        s1_min, s1_max = crop_rule["ph_s1_min"], crop_rule["ph_s1_max"]
        s2_min, s2_max = crop_rule["ph_s2_min"], crop_rule["ph_s2_max"]
        s3_min, s3_max = crop_rule["ph_s3_min"], crop_rule["ph_s3_max"]
        ph_ref = f"{crop_name} pH range ({s1_min}-{s1_max} optimal) | Source: {crop_rule['agronomic_source']}"
    else:
        crop_name = "General Agronomic Crops (Reference)"
        s1_min, s1_max = 6.0, 7.5
        s2_min, s2_max = 5.5, 8.2
        s3_min, s3_max = 4.8, 8.7
        ph_ref = "ICAR General Soil Reaction Scale (1:2.5 Soil:Water) — select a specific crop for crop-calibrated bounds."

    if ph < 5.5:
        reaction = "Strongly/Moderately Acidic"
    elif ph < 6.5:
        reaction = "Slightly Acidic"
    elif ph <= 7.5:
        reaction = "Neutral"
    elif ph <= 8.5:
        reaction = "Moderately Alkaline"
    else:
        reaction = "Strongly Alkaline"

    if s1_min <= ph <= s1_max:
        ph_color = "Green"
        ph_reason = f"pH {ph:.2f} ({reaction}) falls inside the acceptable range ({s1_min}-{s1_max}) for {crop_name}."
        ph_imp = "Maintain current pH with organic manure and balanced fertilization."
    elif s2_min <= ph <= s2_max:
        ph_color = "Yellow"
        ph_reason = f"pH {ph:.2f} ({reaction}) is slightly outside optimal ({s1_min}-{s1_max}) for {crop_name}."
        ph_imp = "Apply agricultural lime if acidic (<6.0) or gypsum + green manure if alkaline (>7.8)."
        limitations.append(f"Mild pH stress ({reaction}) for {crop_name}")
    elif s3_min <= ph <= s3_max:
        ph_color = "Orange"
        ph_reason = f"pH {ph:.2f} ({reaction}) causes moderate nutrient lock-up risk for {crop_name}."
        ph_imp = "Perform soil-test-based lime requirement (acidic) or gypsum + leaching (alkaline) before planting."
        limitations.append(f"Moderate pH limitation ({ph:.2f})")
    else:
        ph_color = "Red"
        ph_reason = f"pH {ph:.2f} ({reaction}) is outside tolerable bounds ({s3_min}-{s3_max}) for {crop_name}."
        ph_imp = "Urgent soil reclamation needed (gypsum/sulphur for sodic-alkaline; dolomitic lime for acidic) or choose tolerant crop."
        limitations.append(f"Severe pH limitation ({ph:.2f})")

    findings.append(SoilParameterFinding("Soil pH (Reaction)", f"{ph:.2f} ({reaction})", ph_color, reaction, ph_reason, ph_imp, ph_ref))
    if ph_color != "Green":
        improvements.append(ph_imp)

    # 2. Electrical Conductivity (Salinity - crop-calibrated when crop_rule exists)
    if crop_rule:
        ec1, ec2, ec3 = crop_rule["ec_s1_max"], crop_rule["ec_s2_max"], crop_rule["ec_s3_max"]
        ec_ref = f"{crop_name} EC threshold (<= {ec1} dS/m) | {crop_rule['agronomic_source']}"
    else:
        ec1, ec2, ec3 = 1.0, 2.0, 4.0
        ec_ref = "ICAR 1:2 Soil:Water EC Reference (Non-saline <1.0 dS/m; Crop tolerance varies)."

    if ec <= ec1:
        ec_color, ec_cond = "Green", "Normal (Non-Saline)"
        ec_reason = f"EC {ec:.2f} dS/m is within acceptable salinity limit (<= {ec1} dS/m)."
        ec_imp = "No salinity remediation needed; avoid over-irrigation with saline groundwater."
    elif ec <= ec2:
        ec_color, ec_cond = "Yellow", "Slightly Saline"
        ec_reason = f"EC {ec:.2f} dS/m requires attention; sensitive seedlings may experience mild osmotic stress."
        ec_imp = "Ensure good drainage and periodic fresh-water flushing."
        limitations.append("Mild salinity buildup")
    elif ec <= ec3:
        ec_color, ec_cond = "Orange", "Moderately Saline"
        ec_reason = f"EC {ec:.2f} dS/m indicates moderate salt accumulation above {ec2} dS/m."
        ec_imp = "Improve subsurface drainage, apply FYM/green manure, and leach salts prior to sowing."
        limitations.append(f"Moderate salinity (EC {ec:.2f} dS/m)")
    else:
        ec_color, ec_cond = "Red", "Highly Saline (Critical)"
        ec_reason = f"EC {ec:.2f} dS/m exceeds crop tolerance ({ec3} dS/m), risking germination failure."
        ec_imp = "Leaching with good-quality water, drainage installation, and salt-tolerant crops required."
        limitations.append(f"Severe salinity (EC {ec:.2f} dS/m)")

    findings.append(SoilParameterFinding("EC (Salinity)", f"{ec:.2f} dS/m", ec_color, ec_cond, ec_reason, ec_imp, ec_ref))
    if ec_color != "Green":
        improvements.append(ec_imp)

    # 3. Organic Carbon (Walkley-Black %)
    oc_ref = "ICAR Walkley-Black Organic Carbon Rating (<0.50% Low, 0.50-0.75% Medium, >0.75% High)"
    if oc >= 0.75:
        oc_color, oc_cond = "Green", "High / Healthy"
        oc_reason = f"Organic carbon {oc:.2f}% supports good microbial activity and water retention."
        oc_imp = "Maintain with crop residue recycling."
    elif oc >= 0.50:
        oc_color, oc_cond = "Yellow", "Medium (Needs Maintenance)"
        oc_reason = f"Organic carbon {oc:.2f}% is moderate (0.50-0.75%) and can decline under intensive tillage."
        oc_imp = "Add 5 t/ha compost/FYM or incorporate green manure annually."
    elif oc >= 0.30:
        oc_color, oc_cond = "Orange", "Low Organic Carbon"
        oc_reason = f"Organic carbon {oc:.2f}% is below 0.50%, reducing soil structure and nutrient holding."
        oc_imp = "Apply 8-10 t/ha FYM/vermicompost and adopt green manuring (Dhaincha/Sunhemp)."
        limitations.append("Low soil organic carbon")
    else:
        oc_color, oc_cond = "Red", "Very Low (Depleted)"
        oc_reason = f"Organic carbon {oc:.2f}% is critically low (<0.30%)."
        oc_imp = "Urgent organic matter buildup: FYM + biofertilizers + residue mulching."
        limitations.append("Critically depleted organic carbon")

    findings.append(SoilParameterFinding("Organic Carbon", f"{oc:.2f} %", oc_color, oc_cond, oc_reason, oc_imp, oc_ref))
    if oc_color in ("Orange", "Red"):
        improvements.append(oc_imp)

    # 4. Available Nitrogen (Alkaline KMnO4 method, kg/ha)
    n_ref = "ICAR Alkaline KMnO4 Available N (<280 Low, 280-560 Medium, >560 High kg/ha)"
    if n_val >= 280:
        n_color, n_cond = "Green", "Medium to Sufficient" if n_val <= 560 else "High"
        n_reason = f"Available N ({n_val:.1f} kg/ha) is adequate as baseline soil reserve."
        n_imp = "Follow standard crop-specific split N schedule."
    elif n_val >= 180:
        n_color, n_cond = "Yellow", "Low (Attention Required)"
        n_reason = f"Available N ({n_val:.1f} kg/ha) is in the Low ICAR class (<280 kg/ha)."
        n_imp = "Increase N dose by ~25% per STCR calibration and apply in 2-3 splits."
        limitations.append("Low available Nitrogen")
    else:
        n_color, n_cond = "Orange", "Very Low (Deficient)"
        n_reason = f"Available N ({n_val:.1f} kg/ha) is severely deficient (<180 kg/ha)."
        n_imp = "Combine organic manure, Rhizobium/Azospirillum biofertilizer, and split Urea."
        limitations.append("Marked Nitrogen deficiency")
    findings.append(SoilParameterFinding("Available Nitrogen (N)", f"{n_val:.1f} kg/ha", n_color, n_cond, n_reason, n_imp, n_ref))

    # 5. Available Phosphorus (Olsen/Bray P, kg/ha)
    p_ref = "ICAR Available P (<10 Low, 10-25 Medium, >25 High kg/ha; Olsen method for neutral/alkaline soils)"
    if p_val >= 25:
        p_color, p_cond = "Green", "High / Sufficient"
        p_reason = f"Available P ({p_val:.1f} kg/ha) is high (>25 kg/ha); maintenance P dose may suffice."
        p_imp = "Reduce basal P2O5 by ~25% to avoid excess buildup."
    elif p_val >= 10:
        p_color, p_cond = "Green", "Medium (Acceptable)"
        p_reason = f"Available P ({p_val:.1f} kg/ha) falls in Medium range (10-25 kg/ha)."
        p_imp = "Apply recommended basal P2O5 dose."
    elif p_val >= 6:
        p_color, p_cond = "Yellow", "Low (Attention Required)"
        p_reason = f"Available P ({p_val:.1f} kg/ha) is Low (<10 kg/ha), limiting early root growth."
        p_imp = "Apply +25% P2O5 basal dose with PSB (Phosphate Solubilizing Bacteria)."
        limitations.append("Low available Phosphorus")
    else:
        p_color, p_cond = "Orange", "Very Low (Deficient)"
        p_reason = f"Available P ({p_val:.1f} kg/ha) is critically low (<6 kg/ha)."
        p_imp = "Apply full basal DAP/SSP + organic matter to reduce P fixation."
        limitations.append("Marked Phosphorus deficiency")
    findings.append(SoilParameterFinding("Available Phosphorus (P)", f"{p_val:.1f} kg/ha", p_color, p_cond, p_reason, p_imp, p_ref))

    # 6. Available Potassium (NH4OAc K, kg/ha)
    k_ref = "ICAR Neutral Normal NH4OAc Available K (<110 Low, 110-280 Medium, >280 High kg/ha)"
    if k_val >= 110:
        k_color, k_cond = "Green", "Medium" if k_val <= 280 else "High"
        k_reason = f"Available K ({k_val:.1f} kg/ha) is adequate for general crop nutrition."
        k_imp = "Apply maintenance potash as per crop plan."
    elif k_val >= 75:
        k_color, k_cond = "Yellow", "Low (Attention Required)"
        k_reason = f"Available K ({k_val:.1f} kg/ha) is Low (<110 kg/ha), affecting drought/disease tolerance."
        k_imp = "Apply +25% K2O (MOP) basal or split dose."
        limitations.append("Low available Potassium")
    else:
        k_color, k_cond = "Orange", "Very Low (Deficient)"
        k_reason = f"Available K ({k_val:.1f} kg/ha) is very low (<75 kg/ha)."
        k_imp = "Ensure full MOP application + recycle crop residues rich in potassium."
        limitations.append("Marked Potassium deficiency")
    findings.append(SoilParameterFinding("Available Potassium (K)", f"{k_val:.1f} kg/ha", k_color, k_cond, k_reason, k_imp, k_ref))

    # Optional Micronutrients (Zinc & Sulphur)
    if soil_test.get("zinc") is not None:
        zn = float(soil_test["zinc"])
        zn_ref = "ICAR DTPA-Extractable Zinc Critical Limit (0.60 ppm)"
        if zn >= 0.60:
            findings.append(SoilParameterFinding("Zinc (Zn)", f"{zn:.2f} ppm", "Green", "Sufficient", f"Zn {zn:.2f} ppm >= 0.60 ppm critical limit.", "No Zn correction required.", zn_ref))
        else:
            imp = "Apply 25 kg/ha Zinc Sulphate (ZnSO4) once in 2-3 seasons or foliar spray 0.5% ZnSO4."
            findings.append(SoilParameterFinding("Zinc (Zn)", f"{zn:.2f} ppm", "Orange", "Deficient", f"Zn {zn:.2f} ppm is below 0.60 ppm critical limit.", imp, zn_ref))
            limitations.append("Zinc micronutrient deficiency (<0.60 ppm)")
            improvements.append(imp)

    if soil_test.get("sulphur") is not None:
        s_val = float(soil_test["sulphur"])
        s_ref = "ICAR CaCl2-Extractable Sulphur Critical Limit (10.0 ppm)"
        if s_val >= 10.0:
            findings.append(SoilParameterFinding("Sulphur (S)", f"{s_val:.1f} ppm", "Green", "Sufficient", f"S {s_val:.1f} ppm >= 10 ppm critical limit.", "No extra S correction needed.", s_ref))
        else:
            imp = "Prefer SSP (contains ~11% S) or apply elemental sulphur / gypsum."
            findings.append(SoilParameterFinding("Sulphur (S)", f"{s_val:.1f} ppm", "Yellow", "Low Sulphur", f"S {s_val:.1f} ppm is below 10 ppm critical limit.", imp, s_ref))
            limitations.append("Low Sulphur (<10 ppm)")
            improvements.append(imp)

    colors = [f.status_color for f in findings]
    if "Red" in colors:
        overall = "Red"
    elif "Orange" in colors:
        overall = "Orange"
    elif "Yellow" in colors:
        overall = "Yellow"
    else:
        overall = "Green"

    return {
        "overall_status": overall,
        "crop_context": crop_name,
        "method_note": method_note,
        "findings": [f.__dict__ for f in findings],
        "limitations": limitations if limitations else ["No major soil chemical limitations detected for the evaluated parameters."],
        "improvements": list(dict.fromkeys(improvements)) if improvements else ["Maintain balanced NPK fertilization and organic matter recycling."],
    }


def evaluate_land_suitability(
    land: Dict[str, Any],
    soil_test: Dict[str, Any],
    weather: Optional[Dict[str, Any]],
    season: str,
    rules: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Evaluate S1 / S2 / S3 / N suitability across all crops in crop_suitability_rules.

    Uses Limiting-Factor + Weighted Screening logic (clearly marked as a
    configurable agronomic screening evaluation, not an official FAO field survey).
    """
    ph = float(soil_test["ph"])
    ec = float(soil_test["ec"])
    depth = float(soil_test.get("soil_depth_cm", 60))
    texture = soil_test.get("soil_texture", "Loam")
    drainage = soil_test.get("drainage", "Well Drained")
    n_val = float(soil_test["nitrogen"])
    p_val = float(soil_test["phosphorus"])
    k_val = float(soil_test["potassium"])
    irrigated = bool(land.get("irrigation_available", 1))
    temp = float(weather["temperature_c"]) if weather else 27.0
    rain = float(weather["rainfall_mm"]) if weather else 800.0

    rank_order = {"S1": 3, "S2": 2, "S3": 1, "N": 0}
    results = []

    for r in rules:
        factor_grades: Dict[str, str] = {}
        reasons: List[str] = []

        # 1. pH grade
        if r["ph_s1_min"] <= ph <= r["ph_s1_max"]:
            factor_grades["Soil pH"] = "S1"
        elif r["ph_s2_min"] <= ph <= r["ph_s2_max"]:
            factor_grades["Soil pH"] = "S2"
            reasons.append(f"pH {ph:.1f} slightly outside S1 ({r['ph_s1_min']}-{r['ph_s1_max']})")
        elif r["ph_s3_min"] <= ph <= r["ph_s3_max"]:
            factor_grades["Soil pH"] = "S3"
            reasons.append(f"pH {ph:.1f} marginal ({r['ph_s3_min']}-{r['ph_s3_max']})")
        else:
            factor_grades["Soil pH"] = "N"
            reasons.append(f"pH {ph:.1f} unsuitable (outside {r['ph_s3_min']}-{r['ph_s3_max']})")

        # 2. EC / Salinity grade
        if ec <= r["ec_s1_max"]:
            factor_grades["Salinity (EC)"] = "S1"
        elif ec <= r["ec_s2_max"]:
            factor_grades["Salinity (EC)"] = "S2"
            reasons.append(f"EC {ec:.2f} dS/m moderately limiting")
        elif ec <= r["ec_s3_max"]:
            factor_grades["Salinity (EC)"] = "S3"
            reasons.append(f"EC {ec:.2f} dS/m marginally limiting")
        else:
            factor_grades["Salinity (EC)"] = "N"
            reasons.append(f"EC {ec:.2f} dS/m exceeds salinity tolerance ({r['ec_s3_max']})")

        # 3. Depth
        if depth >= r["min_depth_s1"]:
            factor_grades["Soil Depth"] = "S1"
        elif depth >= r["min_depth_s2"]:
            factor_grades["Soil Depth"] = "S2"
            reasons.append(f"Depth {depth:.0f} cm below ideal ({r['min_depth_s1']} cm)")
        else:
            factor_grades["Soil Depth"] = "S3"
            reasons.append(f"Shallow soil ({depth:.0f} cm)")

        # 4. Texture & Drainage
        if texture in r["preferred_textures"]:
            factor_grades["Texture"] = "S1"
        else:
            factor_grades["Texture"] = "S2"
            reasons.append(f"Texture '{texture}' differs from preferred {', '.join(r['preferred_textures'][:2])}")

        if drainage in r["preferred_drainage"]:
            factor_grades["Drainage"] = "S1"
        else:
            factor_grades["Drainage"] = "S3" if drainage == "Poorly Drained" else "S2"
            reasons.append(f"Drainage '{drainage}' not ideal")

        # 5. Season & Water
        if season in r["seasons"] or "Annual" in r["seasons"]:
            factor_grades["Season"] = "S1"
        else:
            factor_grades["Season"] = "S3"
            reasons.append(f"Selected season '{season}' outside primary seasons ({', '.join(r['seasons'])})")

        if r["water_requirement"] == "High" and not irrigated and rain < r["rainfall_min"]:
            factor_grades["Water"] = "N"
            reasons.append("High water crop without irrigation & insufficient rainfall")
        elif not irrigated and rain < r["rainfall_min"] * 0.7:
            factor_grades["Water"] = "S3"
            reasons.append("Rainfed moisture deficit risk")
        else:
            factor_grades["Water"] = "S1" if irrigated or rain >= r["rainfall_min"] else "S2"

        # 6. Temperature
        if r["temp_min"] <= temp <= r["temp_max"]:
            factor_grades["Temperature"] = "S1"
        elif (r["temp_min"] - 4) <= temp <= (r["temp_max"] + 4):
            factor_grades["Temperature"] = "S2"
            reasons.append(f"Temperature {temp:.1f}°C near margin")
        else:
            factor_grades["Temperature"] = "S3"
            reasons.append(f"Temperature {temp:.1f}°C outside ideal ({r['temp_min']}-{r['temp_max']}°C)")

        # 7. Soil NPK fertility index (informational / manageable via fertilizer)
        npk_low_count = int(n_val < 200) + int(p_val < 10) + int(k_val < 110)
        factor_grades["Soil NPK"] = "S1" if npk_low_count == 0 else ("S2" if npk_low_count <= 2 else "S3")
        if npk_low_count > 0:
            reasons.append("Low baseline NPK (correctable via precision fertilizer)")

        # Worst physical/chemical/climate limiting factor determines class (Liebig/FAO style),
        # while Soil NPK is manageable so capped at S2 influence
        physical_factors = [v for k, v in factor_grades.items() if k != "Soil NPK"]
        min_rank = min(rank_order[g] for g in physical_factors)
        inv_rank = {v: k for k, v in rank_order.items()}
        final_class = inv_rank[min_rank]

        # Numeric screening score (0-100) for comparison charts
        score_map = {"S1": 100, "S2": 72, "S3": 45, "N": 15}
        avg_score = sum(score_map[g] for g in factor_grades.values()) / len(factor_grades)
        if final_class == "N":
            avg_score = min(avg_score, 32.0)

        results.append({
            "crop_key": r["crop_key"],
            "name_en": r["name_en"],
            "name_te": r["name_te"],
            "category": r["category"],
            "image_path": r["image_path"],
            "suitability_class": final_class,
            "score": round(avg_score, 1),
            "factor_grades": factor_grades,
            "reasons": reasons if reasons else ["All evaluated soil, water, season, and climate parameters are optimal."],
            "varieties": r["varieties"],
            "agronomic_source": r["agronomic_source"],
        })

    results.sort(key=lambda x: (rank_order[x["suitability_class"]], x["score"]), reverse=True)
    return results
