# AgriPilot – AI-Based Intelligent Farming Desktop Application

**AgriPilot** is an integrated Windows desktop application built with **Python, PySide6, SQLite, Scikit-learn, TensorFlow/Keras (MobileNetV2), OpenCV, Matplotlib, Joblib, ReportLab, and Requests**. It connects every step of precision farming—from farmer & land registration through soil health analysis, crop suitability screening, ML crop recommendation, precision fertilizer calculation, weather integration, disease risk prediction, leaf disease screening, 11-stage cultivation guidance, and PDF advisory report generation—into one offline-capable desktop workspace with **English & Telugu** (`తెలుగు`) language support.

---

## Important Honesty & Academic Integrity Disclosures

1. **Demonstration Records (`[DEMO]`)**: Initial database records (`FRM-DEMO-001`, `FRM-DEMO-002`, `LND-DEMO-001`, `LND-DEMO-002`) are explicitly labeled `[DEMO]` and separated from real user records on the Dashboard.
2. **Synthetic Demonstration Datasets**: Because external Kaggle datasets are not bundled directly, `ml/prepare_datasets.py` generates clearly labeled synthetic demonstration datasets (`data/datasets/crop_recommendation_demo.csv` and `data/datasets/disease_risk_demo.csv`). Retrain on real regional datasets before production agronomic deployment (see Dataset Setup below).
3. **Soil Test Attachments**: Attached image/PDF soil reports in Module 3 are stored strictly for manual reference. Automatic OCR extraction is **not** claimed or enabled.
4. **Land Suitability Screening**: Module 5 (`S1/S2/S3/N`) is a configurable software screening evaluation citing NBSS&LUP / Sys et al. (1993) ranges—not an official FAO field survey.
5. **Disease Screening Aid**: Both Module 9 (weather risk ML) and Module 10 (CNN / OpenCV leaf screening) are initial screening aids only; confirm uncertain or severe cases with a local Krishi Vigyan Kendra (KVK) or agronomist.

---

## Integrated 12-Module Workflow

1. **Dashboard**: Live SQLite KPI counters (Real vs Demo), interactive clickable workflow flowchart, weather snapshot, activity breakdown chart, and recent history.
2. **Module 1 – Farmer Registration**: Farmer ID, name, mobile, village, district, state, preferred language, experience, profile cards, CRUD, search, and farmer history.
3. **Module 2 – Land Registration**: Land ID, linked farmer, area conversion (acres/hectares/guntas/bighas), visual soil-type illustrations, irrigation/water source, table + detail view.
4. **Module 3 – Soil Testing**: Laboratory entry (pH, EC, N, P, K, OC, texture, depth, drainage, S, Zn, B, Fe), visual nutrient gauges, ICAR comparison bar chart, and manual reference report attachment.
5. **Module 4 – Soil Health Analysis**: Crop-calibrated or ICAR reference evaluation with Green / Yellow / Orange / Red severity badges, test-method notes, limitations, and remediation steps.
6. **Module 5 – Crop-Specific Land Suitability**: Evaluates `S1 / S2 / S3 / N` across 10 crops with crop cards, factor breakdown, and comparison chart.
7. **Module 6 – ML Crop Recommendation**: Random Forest (`Scikit-learn`) predicting top-3 ranked crops with confidence bars, input validation, missing-value imputation, confusion matrix, and custom CSV retraining.
8. **Module 7 – Precision Fertilizer Recommendation**: Computes DAP (18% N, 46% P₂O₅), Urea (46% N), and MOP (60% K₂O) per hectare and total land area, **enforcing the critical rule to deduct N supplied by DAP before computing Urea** and raising a mandatory review warning if DAP-N exceeds target N.
9. **Module 8 – Weather Integration**: Optional live/forecast retrieval via Open-Meteo API + offline Indian district coordinate lookup + manual offline fallback with explicit `Live / Forecast / Historical / Manual Entry` badges.
10. **Module 9 – Disease Risk Prediction**: Random Forest weather-disease risk classifier (`Low / Medium / High`) with probability chart, contributing factors, associated diseases, and preventive actions.
11. **Module 10 – CNN Plant Disease Detection**: TensorFlow/Keras MobileNetV2 + OpenCV preprocessing pipeline (`ml/train_disease_model.py` & `ml/cnn_disease_model.py`), with transparent OpenCV visual lesion screening fallback when TensorFlow/PlantVillage weights are not yet trained.
12. **Module 11 – Complete Cultivation Guidance**: Bilingual 11-stage visual timeline (Land Prep to Post-Harvest) with SQLite progress tracking.
13. **Module 12 – Reports & History**: ReportLab PDF export embedding Matplotlib charts, tabbed comparison history, and one-click SQLite database backup.

---

## Windows Installation Instructions

1. **Install Python 3.11 – 3.13** from [python.org](https://www.python.org/downloads/) (check *"Add Python to PATH"*).
2. Open **PowerShell** or **Command Prompt** inside the `AgriPilot` folder:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Generate visual assets and train the baseline ML models:
   ```powershell
   python -m services.asset_generator
   python -m ml.prepare_datasets
   python -m ml.train_crop_model
   python -m ml.disease_risk_model
   ```
4. Launch the desktop application:
   ```powershell
   python main.py
   ```

---

## Running in VS Code

1. Open VS Code → **File → Open Folder...** → select `AgriPilot`.
2. Press `Ctrl+Shift+P` → **Python: Select Interpreter** → choose `.venv\Scripts\python.exe` (or your Python 3.13 interpreter).
3. Open `main.py` and click **Run Python File** (▶) or press `F5`.

---

## Real Dataset Replacement Instructions

- **Crop Recommendation Dataset**:
  1. Download [Kaggle Crop Recommendation Dataset](https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset) as `data/datasets/crop_recommendation_real.csv`.
  2. Retrain directly from the CLI or inside Module 6 (`Train on Custom CSV...`):
     ```powershell
     python -m ml.train_crop_model --dataset data/datasets/crop_recommendation_real.csv
     ```
- **PlantVillage Leaf Disease Dataset (MobileNetV2 CNN)**:
  1. Install TensorFlow (`pip install tensorflow`) and download [PlantVillage](https://www.kaggle.com/datasets/emmarex/plantdisease) into `data/datasets/PlantVillage/`.
  2. Train the MobileNetV2 model:
     ```powershell
     python ml/train_disease_model.py --data-dir data/datasets/PlantVillage --epochs 10
     ```

---

## Testing Instructions

Run the automated `pytest` suite covering SQLite CRUD/backup, fertilizer DAP-N deduction & overflow warnings, soil analysis, land suitability, ML pipelines, leaf screening, and PDF generation:

```powershell
pytest -v tests/test_agripilot.py
```

---

## Generating a Windows `.exe` with PyInstaller

Build a standalone distributable Windows folder in `dist/AgriPilot/`:

```powershell
pyinstaller --noconfirm --windowed --name AgriPilot `
  --add-data "assets;assets" `
  --add-data "data;data" `
  --add-data "database/schema.sql;database" `
  --add-data "models;models" `
  --add-data "translations;translations" `
  main.py
```

Run `dist\AgriPilot\AgriPilot.exe` to start the packaged desktop application.
