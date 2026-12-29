# AgriPilot — Agronomic Review & Field-Validation Checklist

> **Important:** AgriPilot's soil health thresholds, suitability classifications (`S1/S2/S3/N`), fertilizer calculations, disease-risk alerts, and leaf-image screening are **software guidance and screening aids only** — not official laboratory prescriptions or Krishi Vigyan Kendra (KVK) advisories. Complete this review with a qualified agronomist or State Agricultural University (SAU) extension specialist before using recommendations in production farming.

## 1. Reviewer Information

- Reviewer Name & Credentials: `________________________`
- Institution / KVK / District: `________________________`
- Target Agro-Climatic Zone & State: `________________________`
- Review Date: `________________________`
- Signature / Approval Status: `[ ] Approved  [ ] Approved with changes  [ ] Hold`

## 2. Soil Health Reference Thresholds (`services/soil_analyzer.py`)

Verify thresholds against the local laboratory extraction method used by the farmer's lab:

| Parameter | Software Default | Extraction Method Assumed | Local Lab Match? | Notes / Adjusted Range |
|---|---|---|---|---|
| Soil pH | 6.0–7.5 (optimal) | 1:2.5 Soil:Water | `[ ] Yes  [ ] No` | |
| EC (Salinity) | ≤ 1.0 dS/m (non-saline) | 1:2 Soil:Water | `[ ] Yes  [ ] No` | |
| Organic Carbon | < 0.50% Low, 0.50–0.75% Med, > 0.75% High | Walkley-Black | `[ ] Yes  [ ] No` | |
| Available N | < 280 Low, 280–560 Med, > 560 High kg/ha | Alkaline KMnO₄ | `[ ] Yes  [ ] No` | |
| Available P | < 10 Low, 10–25 Med, > 25 High kg/ha | Olsen / Bray (confirm acid vs alkaline!) | `[ ] Yes  [ ] No` | |
| Available K | < 110 Low, 110–280 Med, > 280 High kg/ha | Neutral normal NH₄OAc | `[ ] Yes  [ ] No` | |
| Zinc (Zn) | 0.60 ppm critical limit | DTPA-extractable | `[ ] Yes  [ ] No` | |
| Sulphur (S) | 10.0 ppm critical limit | CaCl₂-extractable | `[ ] Yes  [ ] No` | |

## 3. Fertilizer Calculation Engine (`services/fertilizer_engine.py`, `data/fertilizer_reference/fertilizers.json`)

- [ ] Confirm nutrient grades match locally sold bags: Urea (46% N, 45 kg bag), DAP (18% N / 46% P₂O₅, 50 kg bag), MOP (60% K₂O, 50 kg bag).
- [ ] Confirm DAP-first Nitrogen deduction rule (`Urea N = Target N − (DAP × 0.18)`) matches regional practice.
- [ ] Confirm legume / low-N crop safeguard (when `DAP-N > Target N`, Urea set to `0` and **REVIEW REQUIRED** raised suggesting SSP `0-16-0` alternative).
- [ ] Confirm soil-test adjustment factors (`1.25×` Low, `1.0×` Medium, `0.75×` High) vs local STCR (Soil Test Crop Response) target-yield equations.
- [ ] Confirm split application timing (Basal / 20–25 DAS / 45–50 DAS) for each crop and soil texture.
- [ ] Confirm micronutrient & lime/gypsum recommendations require separate lab lime-requirement / gypsum-requirement tests.

## 4. Crop Suitability & ML Crop Recommendation (`services/soil_analyzer.py`, `ml/train_crop_model.py`)

- [ ] Review `crop_suitability_rules` pH, EC, depth, texture, drainage, temperature, and rainfall ranges against NBSS&LUP / SAU crop calendars.
- [ ] Confirm irrigation availability and local canal/borewell reliability rules.
- [ ] Note: `crop_recommendation_real.csv` is the Kaggle educational benchmark (2,200 rows; no district/year metadata). Collect ≥ 50–100 local season/district plots per crop before claiming regional ML accuracy.

## 5. Disease-Risk & Leaf-Image Screening (`ml/disease_risk_model.py`, `ml/cnn_disease_model.py`)

- [ ] Replace `data/datasets/disease_risk_demo.csv` (synthetic demo) with observed regional disease incidence records using columns:
  `temperature, humidity, rainfall, previous_occurrence, crop_key, growth_stage, risk_level` (`Low` / `Medium` / `High`).
- [ ] Retrain with:
  ```powershell
  python -m ml.disease_risk_model --dataset path\to\observed_records.csv
  ```
- [ ] Confirm PlantVillage MobileNetV2 CNN (`93.84%` controlled-background test accuracy, `98.83%` top-3 across 38 classes) is treated as a **screening aid only** on real field photos (field lighting, weeds, mixed infections, and nutrient deficiencies reduce accuracy).
- [ ] Verify pesticide/fungicide label approval, PHI (pre-harvest interval), and CIB&RC compliance before adding any chemical recommendations.

## 6. Translation & Local Communication Review (`translations/*.json`)

- [ ] English (`en.json`) and Telugu (`te.json`) reviewed for agronomic clarity.
- [ ] Native-speaker review completed for the target deployment language among the other 21 scheduled Indian languages before farmer rollout.
