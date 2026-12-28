# AgriPilot – AI-Based Intelligent Farming Desktop Application

**AgriPilot** is an integrated cross-platform desktop application built with **Python, PySide6, SQLite, Scikit-learn, TensorFlow/Keras (MobileNetV2), OpenCV, Matplotlib, Joblib, ReportLab, and Requests**. It connects every step of precision farming—from farmer & land registration through soil health analysis, crop suitability screening, ML crop recommendation, precision fertilizer calculation, weather integration, disease risk prediction, leaf disease screening, 11-stage cultivation guidance, and PDF advisory report generation—into one workspace with **English & Telugu** (`తెలుగు`) language support. An active internet connection is required before the application starts; local database records and bundled models remain on the device.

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
9. **Module 8 – Weather Integration**: Live/forecast retrieval via Open-Meteo, NASA POWER history, manual entry, and optional one-time approximate device location after explicit consent.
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

## Cross-platform desktop execution

AgriPilot uses PySide6 and SQLite, so the same source runs on Windows, Linux and macOS. An active internet connection is checked at startup:

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

If neither connectivity-check endpoint can be reached, AgriPilot displays an error and exits. The check contacts Google or Cloudflare over HTTPS without sending farmer data. Local records are still stored on the device, but the application will not open offline.

On the Weather page, **Use Current Location** first asks for in-app consent and then requests approximate location permission for **while AgriPilot is in use**. AgriPilot requests a single location fix; it does not track in the background. Coordinates are sent to Open-Meteo or NASA POWER only after you request weather/history and are saved with the resulting weather records. Location Services must be enabled in the operating system, and device/provider support can vary. You can decline and enter coordinates manually.

Build a native desktop package with:

```bash
python build_app.py
```

The output is written to `dist/AgriPilot/` on Windows/Linux or
`dist/AgriPilot.app/` on macOS depending on PyInstaller and platform settings.
The `.github/workflows/cross-platform.yml` workflow runs regression tests, checks
translation bundles, and builds packages on Windows, Linux, and macOS. CI builds
do not replace GUI testing on actual devices and display configurations.
The package includes the application models and demo/reference data, but excludes
the local SQLite database, real crop CSV, and large PlantVillage image archive.
In packaged builds the database and camera captures are stored in the user's
platform-specific AgriPilot data directory, not inside the application bundle.

## Authentication and language behavior

- New accounts and returning users are verified with OTP before the dashboard opens.
- Development mode is used automatically when SMTP/SMS delivery is not configured.
  It visibly labels the OTP and must not be used for production accounts.
- Copy `.env.example` to `.env` and configure either email (`SMTP_HOST`, `SMTP_PORT`,
  `SMTP_FROM`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`) or SMS (Twilio
  `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, or an
  `SMS_WEBHOOK_URL` and optional `SMS_WEBHOOK_TOKEN`). Keep credentials local and
  ignored by Git. Test delivery before setting `APP_ENV=production`; production
  authentication fails closed if OTP delivery is unavailable.
- All 22 scheduled languages are selectable, but selection does not mean the whole
  application is translated. In the keyed translation bundles, English and Telugu
  plus 19 machine-draft languages contain all 60 English keys. The Bodo and Kashmiri
  bundles remain at 5/60 keys (8.3%) because the draft provider does not support those
  language codes. Other interface text is not guaranteed to be localized, and missing
  keys fall back to English. Machine drafts are unreviewed; have native speakers review
  them before relying on any translated farm guidance.
- Run `python tools/check_translations.py` to see per-language key coverage and
  missing strings. Use `--min-coverage 100` to require complete coverage; the
  default reports current gaps while still failing on invalid files or placeholder
  mismatches. The audit covers keyed translation files, not hard-coded UI text;
  passing it does not certify translation quality or complete application localization.
- `python tools/draft_translations.py` can draft incomplete supported bundles. It
  requires internet access and sends only static English UI labels to the keyless,
  unofficial Google Translate endpoint; it does not send farmer records. Bodo and
  Kashmiri still require a human translator with this provider.

## External AI configuration

The assistant supports the local Ollama HTTP API without an API key, or hosted AI services
with their own provider-issued credentials. It does not send records to a hosted provider unless
the **Use AI API with saved record context** checkbox is enabled.
When the local Ollama API is ready, the assistant selects it by default and shows a thinking
message while its answer is generated in the background. Hosted providers remain unchecked
until you explicitly opt in.

### Local AI API (no provider key)

```powershell
Copy-Item .env.example .env
# Install Ollama from https://ollama.com/download, then in a terminal:
ollama pull llama3.2
# Keep the Ollama service running and launch AgriPilot:
python main.py
```

AgriPilot calls Ollama at `http://127.0.0.1:11434/api/chat`. Set `OLLAMA_BASE_URL` and
`OLLAMA_MODEL` in `.env` to use a different local endpoint/model. Model downloads require
internet and disk space; inference runs on the local machine. The Assistant reports when
Ollama is unavailable or the selected model has not been pulled.

### Hosted AI providers (optional)

To select a hosted provider instead, change `AI_PROVIDER=ollama` in `.env` to `openai`,
`gemini`, `anthropic`, or `auto`, then configure the matching credentials:

```text
# OpenAI
AI_PROVIDER=openai
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini
# Google Gemini
AI_PROVIDER=gemini
GEMINI_API_KEY=your-key
GEMINI_MODEL=gemini-1.5-flash
# Anthropic Claude
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=your-key
ANTHROPIC_MODEL=claude-3-5-haiku-latest
# Generic OpenAI-compatible API
AI_PROVIDER=auto
AI_API_KEY=your-key
AI_API_URL=https://provider.example/v1/chat/completions
AI_MODEL=model-name
```

The app loads `.env` automatically. The real `.env` file is Git-ignored; only the placeholder
`.env.example` is tracked. Never commit API keys. Weather continues to use the keyless Open-Meteo
service; crop/disease inference uses the app's local models and datasets.

---

## Public APIs and dataset acquisition

The project has these API integrations; the keyless public services work without API credentials:

| Integration | Use | Key required | Notes |
|---|---|---:|---|
| Open-Meteo | Geocoding, live weather, forecasts | No | Existing weather workflow; free use is non-commercial and requires attribution. |
| NASA POWER | Historical gridded daily temperature, humidity, rainfall | No | Weather page can import historical observations for supplied coordinates. |
| ISRIC SoilGrids | Mapped topsoil estimates (pH, carbon, texture and related layers) | No | Soil Testing shows estimates separately; these are not lab results. |
| Ollama | Local chat completions | No | Install Ollama and pull `llama3.2`; model inference is local. |
| Hosted LLM providers | Optional assistant | Yes | Provider account/key is user-supplied; no credentials are bundled. |

Real crop recommendation data has been downloaded to
`data/datasets/crop_recommendation_real.csv` (2,200 rows, eight expected columns).
It is a Kaggle educational benchmark rather than a regionally validated crop advisory.
The Random Forest was trained on this file and evaluated on a random held-out split
(440 records; 99.55% accuracy). This is not a geographic or independent field validation;
do not interpret the score as field-ready agricultural accuracy. See
`models/crop_model_metrics.json`.

The PlantVillage image dataset has been downloaded locally from the public Hugging Face mirror:
54,305 labeled images across 38 class folders, licensed CC BY-SA 3.0 per its dataset card.
Attribution is kept in `data/datasets/PlantVillage/ATTRIBUTION.txt`. Check the source card and
preserve share-alike obligations before redistributing it.

The MobileNetV2 disease CNN has been trained and is loaded by the app when TensorFlow is
installed. The saved model was trained for 25 epochs on up to 250 images per class
(9,402 images total; 7,520 train, 941 validation, 941 test) at 128x128 resolution.
On the stratified random image-level test split it achieved 93.84% top-1 accuracy,
98.83% top-3 accuracy, and 93.83% macro F1. These are controlled PlantVillage benchmark
results only: the split is not grouped by plant, location, or near-duplicate image, so
these scores do not establish real-field performance. See
`models/cnn_disease_metrics.json` and `models/cnn_confusion_matrix.png`.

```powershell
python data/download_datasets.py plantvillage
python ml/train_disease_model.py --data-dir data/datasets/PlantVillage --img-size 128 --max-per-class 250 --epochs 25
```

The PlantVillage transfer is resumable using `curl`; its archive is about 2.18 GB.
The crop CSV is served via Kaggle and may require account credentials. Set
`KAGGLE_USERNAME` and `KAGGLE_KEY` only if prompted; never commit them. To download
all supported datasets:

```powershell
python data/download_datasets.py all
```

The machine-readable API status, source URLs, licenses, and download state are in
`data/datasets/dataset_info.json`. Demo crop and disease-risk CSVs remain explicitly synthetic.
Install TensorFlow (`pip install tensorflow`) to enable the trained CNN. Without TensorFlow,
the app uses its clearly labeled visual-screening fallback.

Blank field-data templates are in `data/validation_templates/` for crop observations,
disease-risk observations, and expert-labeled leaf images. They contain headers only,
not validation records. Use consented, non-identifying data; keep plant/location groups
separate when forming a test set to reduce near-duplicate leakage. These templates do
not themselves establish regional model performance.

## Real Dataset Replacement Instructions

- **Crop Recommendation Dataset**:
  1. Download [Kaggle Crop Recommendation Dataset](https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset) as `data/datasets/crop_recommendation_real.csv`.
  2. Retrain directly from the CLI or inside Module 6 (`Train on Custom CSV...`):
     ```powershell
     python -m ml.train_crop_model --dataset data/datasets/crop_recommendation_real.csv
     ```
- **PlantVillage Leaf Disease Dataset (MobileNetV2 CNN)**:
  1. Install TensorFlow (`pip install tensorflow`) and download the dataset using the
     project downloader above (or place the licensed class-folder images under
     `data/datasets/PlantVillage/`).
  2. Reproduce the capped CPU training run:
     ```powershell
     python ml/train_disease_model.py --data-dir data/datasets/PlantVillage --img-size 128 --max-per-class 250 --epochs 25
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
