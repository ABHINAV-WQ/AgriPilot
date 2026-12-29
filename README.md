# AgriPilot – AI-Based Intelligent Farming Desktop Application

**AgriPilot** is an integrated cross-platform desktop application built with **Python, PySide6, SQLite, Scikit-learn, TensorFlow/Keras (MobileNetV2), OpenCV, Matplotlib, Joblib, ReportLab, and Requests**. It connects every step of precision farming—from farmer & land registration through soil health analysis, crop suitability screening, ML crop recommendation, precision fertilizer calculation, weather integration, disease risk prediction, leaf disease screening, 11-stage cultivation guidance, and PDF advisory report generation—into one workspace with **English & Telugu** (`తెలుగు`) language support. An active internet connection is required before the application starts; local database records and bundled models remain on the device.

---

## Important Honesty & Academic Integrity Disclosures

1. **Demonstration Records (`[DEMO]`)**: Initial database records (`FRM-DEMO-001`, `FRM-DEMO-002`, `LND-DEMO-001`, `LND-DEMO-002`) are explicitly labeled `[DEMO]` and separated from real user records on the Dashboard.
2. **Synthetic Demonstration Datasets**: Because external Kaggle datasets are not bundled directly, `ml/prepare_datasets.py` generates clearly labeled synthetic demonstration datasets (`data/datasets/crop_recommendation_demo.csv` and `data/datasets/disease_risk_demo.csv`). Retrain on real regional datasets before production agronomic deployment (see Dataset Setup below).
3. **Soil Test Attachments & Optional Draft Extraction**: Attached image/PDF soil reports in Module 3 are stored for manual reference. An optional `Extract Draft (Optional)` helper (`services/soil_ocr.py`) supports digital PDFs (when `pypdf`/`pymupdf` is installed), images (when `pytesseract` + Tesseract binary is installed), or plain text cards — always flagging extracted numbers as **unverified drafts** requiring manual confirmation before saving.
4. **Land Suitability Screening & Agronomic Review**: Module 5 (`S1/S2/S3/N`) and Module 7 fertilizer math are software guidance citing ICAR / NBSS&LUP / Sys et al. (1993) ranges — not official lab or field prescriptions. See [docs/AGRONOMIC_REVIEW_CHECKLIST.md](docs/AGRONOMIC_REVIEW_CHECKLIST.md) for the structured KVK/agronomist sign-off checklist.
5. **Disease Screening Aid**: Both Module 9 (weather risk ML trained on synthetic demo data unless replaced + wetness-stress cross-check) and Module 10 (MobileNetV2 CNN trained on PlantVillage controlled-background images, with OpenCV fallback if weights are absent) are initial screening aids only; confirm uncertain or severe cases with a local Krishi Vigyan Kendra (KVK) or agronomist.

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

## Installable mobile & desktop web app (PWA)

The repository includes a FastAPI-backed Progressive Web App in `webapp/`. It reuses
the Python farming services and can be installed from a supported browser; it is not
a native APK or App Store package.

### Mobile major-project demonstration mode

For a one-device or same-Wi-Fi demonstration, add these values to a local `.env` file:

```dotenv
APP_ENV=development
AGRIPILOT_DEMO_MODE=1
```

Then run:

```powershell
python run_webapp.py
```

Open the phone/LAN address printed in the terminal, or open `http://127.0.0.1:8000`
on the demonstration computer. Select **Open mobile demo** on the sign-in screen.
Demo login is available only while `APP_ENV=development`; it is automatically disabled
in production.

This is a **major-project demonstration/PWA**, not a native mobile application.
It requires the host computer or server to remain running. Plain HTTP on a LAN is
unsuitable for public use and cannot provide the same security as HTTPS. Install
prompts and location services require HTTPS, except on `localhost`.

Demonstration limitations:

- Live weather/API testing, regional agronomic approval, field validation of ML
  models, native-speaker translation review, desktop GUI testing, and public
  security testing remain future work.
- Demo disease-risk data is synthetic and crop recommendations are not
  regionally validated.
- Soil, fertilizer, suitability, and disease outputs are demonstration aids,
  not agronomic prescriptions or medical/field diagnoses.
- All signed-in accounts share the same farm workspace on one installation.

Run locally:

```powershell
python -m pip install -r requirements.txt
python run_webapp.py
```

The server prints its local and same-Wi-Fi addresses. A phone can open the same-Wi-Fi
address to preview the app, but plain HTTP on a LAN address is not a secure browser
context; installation, service workers, and device location require HTTPS. Deploy behind
an HTTPS reverse proxy or hosting platform before installing on a phone.

- **Android:** Open the HTTPS app URL in Chrome, sign in, then choose **Install app**
  (or use Chrome's **Install app** menu).
- **iPhone/iPad:** Open the HTTPS app URL in Safari, tap **Share → Add to Home Screen**.
- **Desktop:** Open the HTTPS app URL in Chrome or Edge and choose **Install Agripilot**.

The mobile Weather screen asks for consent before requesting a one-time browser location
fix. Coordinates are sent only when you choose a weather lookup. The server stores farm
records in a persistent SQLite database; all signed-in accounts on one installation share
that farm workspace, so only give account access to trusted operators.

All modules are reachable from the mobile navigation bar (swipe it horizontally to see
every section). Existing farmer, land, soil-test, weather, recommendation, risk, and
activity records remain server-side; use **History & Reports** to review activity,
download a farmer PDF, or export the workspace database.

### Keeping or importing existing records

When both the desktop app and PWA are run from this source checkout without
`AGRIPILOT_DB_PATH`, they use `database/agripilot.db`. For the packaged Windows desktop
app, the database is normally `%APPDATA%\AgriPilot\agripilot.db`; point the PWA at that
database to use it directly:

```powershell
$env:AGRIPILOT_DB_PATH = "$env:APPDATA\AgriPilot\agripilot.db"
python run_webapp.py
```

To merge records into the PWA database instead, first preview the merge, then run it
without `--dry-run`. The utility makes a timestamped backup of the target before writing:

```powershell
python tools/merge_app_data.py --source "$env:APPDATA\AgriPilot\agripilot.db" --target "database\agripilot.db" --dry-run
python tools/merge_app_data.py --source "$env:APPDATA\AgriPilot\agripilot.db" --target "database\agripilot.db"
```

Docker uses a separate database at `/app/persist/agripilot.db`, backed by the ignored
`agripilot-storage/` host directory. Copy an existing database there before first start,
or merge records with the utility above; Docker does not automatically use the desktop
database.

For production, set `APP_ENV=production`, configure real SMTP or SMS OTP delivery, and
set a long random `AGRIPILOT_REGISTRATION_KEY` in the server's environment. Keep `.env`
private and serve the app only over HTTPS. Development mode can show OTPs on-screen and
must not be exposed publicly. `Dockerfile` and `docker-compose.yml` provide a production
container setup with Caddy HTTPS and persistent database storage.

### Deploy to a Linux VPS with Docker Compose and Caddy

This deployment uses a domain you control. The domain's DNS must point to the VPS, and
the VPS firewall must allow inbound TCP ports 80 and 443 (UDP 443 is optional for HTTP/3).
Only Caddy publishes public ports; AgriPilot's port 8000 stays inside the Docker network.

1. Install Docker Engine and the Docker Compose plugin on the VPS. Copy/clone this project
   to the VPS, then enter the project directory.
2. Create the private environment file and storage directory:

   ```sh
   cp .env.example .env
   mkdir -p agripilot-storage
   chmod 600 .env
   ```

3. Edit `.env` on the VPS. Set `AGRIPILOT_DOMAIN` to the domain (without `https://`) and
   `AGRIPILOT_REGISTRATION_KEY` to a long random secret. Configure working SMTP or SMS OTP
   delivery before opening registration. Docker Compose forces `APP_ENV=production`, so
   development OTP display is disabled. Never commit or share `.env`.
4. If bringing existing data, back it up first and place the SQLite file at
   `agripilot-storage/agripilot.db` **before the first start**. The project-run database
   is `database/agripilot.db`; the packaged Windows desktop database is normally
   `%APPDATA%\AgriPilot\agripilot.db`. The files are separate—copy or merge the one you
   intend to use. Keep the original backup safe.
5. Start the app:

   ```sh
   docker compose up -d --build
   docker compose ps
   ```

   Caddy obtains and renews the HTTPS certificate automatically when the DNS and
   firewall are correct. Check `docker compose logs -f caddy` if certificate setup
   doesn't complete. The app is then available at `https://<AGRIPILOT_DOMAIN>`.
6. Open that HTTPS address on the phone and install it from Chrome (Android) or Safari
   (iPhone/iPad). The host must remain online. The `agripilot-storage/` directory and
   Caddy certificate volumes persist across container rebuilds; make separate database
   backups regularly.

The container includes TensorFlow CPU and the bundled models, so choose a VPS with
enough memory and disk for the image and model startup. Hosted AI is optional; when
enabled, configure its provider and key in the private `.env`. The default Ollama address
is local to a container and will not reach an Ollama process on another machine unless
you configure a reachable Ollama URL.

### Host directly from a Windows home PC without Docker

This avoids Docker and WSL. The PC and home internet must remain on whenever someone
uses the public address. Your router and ISP must allow incoming connections.

1. In your domain provider's DNS settings, point `agripilot.com` to your home public IPv4
   with an **A** record (`@` → public IPv4; no `https://`). If the address changes, enable
   your DNS provider's dynamic-IP updater.
2. Check that the router has a public IP; some ISPs use CGNAT, which blocks normal port
   forwarding. Reserve a local IP for the PC in the router. Forward **TCP 80 and 443**
   to that PC, and allow those ports through the Windows firewall. Do not forward port
   8000.
3. Install Caddy using the [official instructions](https://caddyserver.com/docs/install).
   In the project folder, copy `.env.example` to `.env` if you do not already have one.
   Set `APP_ENV=production`, a strong `AGRIPILOT_REGISTRATION_KEY`, and working SMTP or
   SMS OTP delivery. For Gmail, use `smtp.gmail.com`, port `587`, TLS enabled, your Gmail
   address for both `SMTP_FROM` and `SMTP_USERNAME`, and a Google App Password (not your
   normal account password) for `SMTP_PASSWORD`. Create an App Password in your Google
   Account after enabling 2-Step Verification. Keep `.env` private. The Windows launcher
   loads this file automatically; values already set in the process environment take
   precedence.
4. Open a PowerShell terminal in the project folder and run the backend:

   ```powershell
   $env:AGRIPILOT_HOST = "127.0.0.1"
   $env:AGRIPILOT_PORT = "8000"
   python run_webapp.py
   ```

   This source-run setup uses `database\agripilot.db` by default, so the existing local
   database stays on this PC.
5. In a second terminal in the project folder, start HTTPS:

   ```powershell
   caddy run --config .\Caddyfile.windows
   ```

   When DNS resolves and ports 80/443 are reachable, Caddy obtains the HTTPS certificate
   and the public address is `https://agripilot.com`.
6. Keep both terminals and the PC running while the site is in use. Press Ctrl+C in both
   terminals to stop it; restart with the commands above.

This makes the sign-in page publicly reachable, so production OTP delivery and the
registration key are required. If the ISP uses CGNAT or blocks incoming ports, this
direct-home route cannot provide the public address.

---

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
- All 22 scheduled languages plus English (`23` bundles under `translations/`) now contain
  **100% of keyed UI strings (60/60 keys, 0 missing)** and pass
  `python tools/check_translations.py --min-coverage 100`.
  English and Telugu are the primary curated bundles; the remaining 21 scheduled-language
  bundles are unreviewed drafts and should receive native-speaker review before public
  farmer rollout. Some secondary module text in Python UI files remains in English.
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
`data/datasets/crop_recommendation_real.csv` (2,200 rows, 22 crops, zero nulls/duplicates).
It is a Kaggle educational benchmark rather than a regionally validated crop advisory.
The Random Forest was trained and evaluated with a held-out split (`99.55%`), 5-fold
stratified CV (`99.55% ± 0.14%`), and measurement-noise stress tests (`98.18%` at ±5% std,
`95.45%` at ±10% std, `88.41%` at ±20% std, `67.95%` at ±35% std). This is internal
benchmark evaluation — not geographic or independent field validation; do not interpret the
score as field-ready agricultural accuracy. See `models/crop_model_metrics.json`.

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
separate when forming a test set to reduce near-duplicate leakage. Validate collected CSVs
before retraining with:

```powershell
python tools/validate_field_data.py crop path\to\crop_field_observations.csv
python tools/validate_field_data.py disease-risk path\to\disease_risk_observations.csv
python tools/validate_field_data.py leaf path\to\leaf_disease_observations.csv
```

These templates and checks do not themselves establish regional model performance.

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
