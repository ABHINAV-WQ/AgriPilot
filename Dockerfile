FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AGRIPILOT_HOST=0.0.0.0 \
    AGRIPILOT_PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    pypdf pytesseract tensorflow-cpu

COPY assets ./assets
COPY data/crop_profiles ./data/crop_profiles
COPY data/disease_knowledge ./data/disease_knowledge
COPY data/fertilizer_reference ./data/fertilizer_reference
COPY data/validation_templates ./data/validation_templates
COPY data/datasets/dataset_info.json ./data/datasets/dataset_info.json
COPY data/datasets/crop_recommendation_demo.csv ./data/datasets/crop_recommendation_demo.csv
COPY data/datasets/disease_risk_demo.csv ./data/datasets/disease_risk_demo.csv
COPY database/schema.sql ./database/schema.sql
COPY ml ./ml
COPY models ./models
COPY services ./services
COPY translations ./translations
COPY webapp ./webapp
COPY run_webapp.py .

EXPOSE 8000
CMD ["python", "run_webapp.py"]
