"""Precision Fertilizer Calculation Engine (Module 7).

Uses verified fertilizer nutrient grades (Urea 46% N, DAP 18% N & 46% P2O5,
MOP 60% K2O) and enforces the critical agronomic rule: subtract N supplied
by DAP before calculating Urea, flagging an explicit review warning whenever
DAP-N exceeds the nitrogen target.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional


BASE_DIR = Path(__file__).resolve().parent.parent
FERT_REF_PATH = BASE_DIR / "data" / "fertilizer_reference" / "fertilizers.json"

UNIT_TO_HECTARES = {
    "hectare": 1.0,
    "hectares": 1.0,
    "ha": 1.0,
    "acre": 0.404686,
    "acres": 0.404686,
    "gunta": 0.010117,
    "guntas": 0.010117,
    "bigha": 0.2508,
    "sq_meter": 0.0001,
}


def convert_to_hectares(area: float, unit: str) -> float:
    factor = UNIT_TO_HECTARES.get(unit.strip().lower(), 1.0)
    return round(float(area) * factor, 4)


def _load_adjustment_rules() -> Dict[str, Any]:
    if FERT_REF_PATH.exists():
        data = json.loads(FERT_REF_PATH.read_text(encoding="utf-8"))
        return data.get("soil_test_adjustment_rules", {})
    return {
        "nitrogen_kg_ha": {"low_max": 280, "medium_max": 560, "low_factor": 1.25, "medium_factor": 1.0, "high_factor": 0.75},
        "phosphorus_kg_ha": {"low_max": 10, "medium_max": 25, "low_factor": 1.25, "medium_factor": 1.0, "high_factor": 0.75},
        "potassium_kg_ha": {"low_max": 110, "medium_max": 280, "low_factor": 1.25, "medium_factor": 1.0, "high_factor": 0.75},
    }


def classify_and_adjust(
    soil_val: float,
    base_req: float,
    rule: Dict[str, float],
) -> Dict[str, Any]:
    if soil_val < rule["low_max"]:
        rating = "Low"
        factor = rule["low_factor"]
    elif soil_val <= rule["medium_max"]:
        rating = "Medium"
        factor = rule["medium_factor"]
    else:
        rating = "High"
        factor = rule["high_factor"]
    adjusted = round(base_req * factor, 2)
    return {"rating": rating, "factor": factor, "adjusted_kg_ha": adjusted}


def calculate_fertilizer_plan(
    crop_req: Dict[str, Any],
    soil_n: float,
    soil_p: float,
    soil_k: float,
    land_area_ha: float,
    growth_stage: str = "Full Season Plan",
    target_yield_q_ha: Optional[float] = None,
) -> Dict[str, Any]:
    """Calculate precision fertilizer quantities using DAP -> Urea -> MOP sequence."""
    if land_area_ha <= 0:
        raise ValueError("Land area in hectares must be greater than zero.")

    rules = _load_adjustment_rules()

    base_n = float(crop_req["required_n_kg_ha"])
    base_p2o5 = float(crop_req["required_p2o5_kg_ha"])
    base_k2o = float(crop_req["required_k2o_kg_ha"])

    # Optional proportional target-yield scaling (bounded cleanly within 0.8x - 1.25x)
    default_yield = float(crop_req.get("target_yield_q_ha") or 0)
    yield_note = ""
    if target_yield_q_ha and default_yield > 0 and target_yield_q_ha > 0:
        ratio = max(0.80, min(1.25, target_yield_q_ha / default_yield))
        base_n = round(base_n * ratio, 2)
        base_p2o5 = round(base_p2o5 * ratio, 2)
        base_k2o = round(base_k2o * ratio, 2)
        yield_note = f" (Target yield scaled by {ratio:.2f}x relative to {default_yield:.1f} q/ha baseline)"

    n_adj_info = classify_and_adjust(soil_n, base_n, rules["nitrogen_kg_ha"])
    p_adj_info = classify_and_adjust(soil_p, base_p2o5, rules["phosphorus_kg_ha"])
    k_adj_info = classify_and_adjust(soil_k, base_k2o, rules["potassium_kg_ha"])

    adj_n = n_adj_info["adjusted_kg_ha"]
    adj_p2o5 = p_adj_info["adjusted_kg_ha"]
    adj_k2o = k_adj_info["adjusted_kg_ha"]

    # Growth stage multiplier if farmer requests only a specific stage remaining
    stage_weights = {
        "Full Season Plan": 1.0,
        "Basal (Sowing / Transplanting)": 1.0,
        "Vegetative / Tillering": 0.40,
        "Flowering / Panicle Initiation": 0.35,
    }
    stage_note = ""
    if growth_stage in ("Vegetative / Tillering", "Flowering / Panicle Initiation"):
        # Only top-dress N (and K if split) typically applies mid-season
        w = stage_weights[growth_stage]
        adj_n = round(adj_n * w, 2)
        adj_p2o5 = 0.0
        adj_k2o = round(adj_k2o * (0.25 if growth_stage == "Flowering / Panicle Initiation" else 0.0), 2)
        stage_note = f"Mid-season stage ({growth_stage}): Basal DAP omitted; split N/K top-dressing computed."

    # Step 1: DAP (18% N, 46% P2O5) supplies P2O5 target
    dap_kg_ha = round(adj_p2o5 / 0.46, 2) if adj_p2o5 > 0 else 0.0
    n_from_dap_kg_ha = round(dap_kg_ha * 0.18, 2)

    # Step 2: Subtract N supplied by DAP before calculating Urea (46% N)
    needs_review = False
    warning_message = ""
    if n_from_dap_kg_ha > adj_n:
        needs_review = True
        urea_kg_ha = 0.0
        ssp_alt_kg_ha = round(adj_p2o5 / 0.16, 2)
        warning_message = (
            f"REVIEW REQUIRED: DAP ({dap_kg_ha:.1f} kg/ha) supplies {n_from_dap_kg_ha:.1f} kg N/ha, "
            f"which exceeds the crop's adjusted Nitrogen target ({adj_n:.1f} kg N/ha). "
            f"Urea has been set to 0 kg/ha. Please review with an agronomist or consider "
            f"substituting DAP with SSP (0% N, 16% P2O5; ~{ssp_alt_kg_ha:.1f} kg/ha) plus targeted Urea."
        )
    else:
        remaining_n = adj_n - n_from_dap_kg_ha
        urea_kg_ha = round(remaining_n / 0.46, 2) if remaining_n > 0 else 0.0

    # Step 3: MOP (60% K2O)
    mop_kg_ha = round(adj_k2o / 0.60, 2) if adj_k2o > 0 else 0.0

    # Total quantities for registered land area
    total_dap_kg = round(dap_kg_ha * land_area_ha, 2)
    total_urea_kg = round(urea_kg_ha * land_area_ha, 2)
    total_mop_kg = round(mop_kg_ha * land_area_ha, 2)

    # Split schedule
    if growth_stage in ("Vegetative / Tillering", "Flowering / Panicle Initiation"):
        split_schedule = [
            {
                "stage": growth_stage,
                "timing": "Immediate top-dressing on moist soil",
                "dap_kg": total_dap_kg,
                "urea_kg": total_urea_kg,
                "mop_kg": total_mop_kg,
            }
        ]
    else:
        u1 = round(total_urea_kg * 0.34, 2)
        u2 = round(total_urea_kg * 0.33, 2)
        u3 = round(total_urea_kg - u1 - u2, 2)
        m1 = round(total_mop_kg * 0.50, 2)
        m2 = round(total_mop_kg - m1, 2)
        split_schedule = [
            {
                "stage": "Basal (At Sowing / Transplanting)",
                "timing": "Day 0 (Incorporate into soil)",
                "dap_kg": total_dap_kg,
                "urea_kg": u1,
                "mop_kg": m1,
            },
            {
                "stage": "Active Vegetative / Tillering",
                "timing": "20 - 25 Days After Sowing/Transplanting",
                "dap_kg": 0.0,
                "urea_kg": u2,
                "mop_kg": 0.0,
            },
            {
                "stage": "Panicle Initiation / Flowering",
                "timing": "45 - 50 Days After Sowing/Transplanting",
                "dap_kg": 0.0,
                "urea_kg": u3,
                "mop_kg": m2,
            },
        ]

    source_ref = (
        f"{crop_req['source_name']} ({crop_req['publication_year']}){yield_note}. "
        "Note: Soil-test interpretation and local agronomist validation are essential before field application."
    )
    if stage_note:
        source_ref += f" {stage_note}"

    return {
        "crop_key": crop_req["crop_key"],
        "region": crop_req["region"],
        "season": crop_req["season"],
        "variety": crop_req["variety"],
        "growth_stage": growth_stage,
        "land_area_ha": round(land_area_ha, 4),
        "target_n_kg_ha": base_n,
        "target_p2o5_kg_ha": base_p2o5,
        "target_k2o_kg_ha": base_k2o,
        "soil_ratings": {
            "N": n_adj_info["rating"],
            "P": p_adj_info["rating"],
            "K": k_adj_info["rating"],
        },
        "adj_n_kg_ha": adj_n,
        "adj_p2o5_kg_ha": adj_p2o5,
        "adj_k2o_kg_ha": adj_k2o,
        "dap_kg_ha": dap_kg_ha,
        "n_from_dap_kg_ha": n_from_dap_kg_ha,
        "urea_kg_ha": urea_kg_ha,
        "mop_kg_ha": mop_kg_ha,
        "total_dap_kg": total_dap_kg,
        "total_urea_kg": total_urea_kg,
        "total_mop_kg": total_mop_kg,
        "bags": {
            "dap_50kg": round(total_dap_kg / 50.0, 2),
            "urea_45kg": round(total_urea_kg / 45.0, 2),
            "mop_50kg": round(total_mop_kg / 50.0, 2),
        },
        "needs_review": needs_review,
        "warning_message": warning_message,
        "split_schedule": split_schedule,
        "source_reference": source_ref,
    }
