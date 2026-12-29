"""Offline, record-grounded farming assistant."""

from __future__ import annotations

from typing import Any, Dict
import os
import requests
from services.local_config import load_local_env

load_local_env()


class FarmingAssistant:
    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx

    def external_status(self) -> tuple[bool, str]:
        provider = os.getenv("AI_PROVIDER", "auto").lower()
        if provider == "ollama":
            return self._ollama_status()
        if provider in ("auto", "openai") and os.getenv("OPENAI_API_KEY"):
            return True, "OpenAI external AI"
        if provider in ("auto", "gemini") and os.getenv("GEMINI_API_KEY"):
            return True, "Google Gemini external AI"
        if provider in ("auto", "anthropic") and os.getenv("ANTHROPIC_API_KEY"):
            return True, "Anthropic external AI"
        if provider in ("auto", "openai-compatible") and os.getenv("AI_API_KEY") and os.getenv("AI_API_URL"):
            return True, "OpenAI-compatible external AI"
        if provider != "auto":
            return False, f"{provider} is selected but its credentials are not configured"
        return self._ollama_status()

    @staticmethod
    def _ollama_url() -> str:
        return os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")

    @staticmethod
    def _ollama_model() -> str:
        return os.getenv("OLLAMA_MODEL", "llama3.2")

    def _ollama_status(self) -> tuple[bool, str]:
        try:
            response = requests.get(f"{self._ollama_url()}/api/tags", timeout=2)
            response.raise_for_status()
            models = response.json().get("models", [])
            model_names = [item.get("name", "") for item in models]
            requested = self._ollama_model()
            if any(name == requested or name.split(":")[0] == requested.split(":")[0] for name in model_names):
                return True, f"Ollama local API ready ({requested})"
            return False, f"Ollama is running; download model '{requested}' with: ollama pull {requested}"
        except requests.RequestException:
            return False, "Ollama local API not running (install/start Ollama; no key required)"
        except (ValueError, AttributeError):
            return False, "Ollama responded with an invalid model list"

    def _ollama_answer(self, question: str, local_answer: str) -> tuple[bool, str]:
        model = self._ollama_model()
        payload = {
            "model": model,
            "stream": False,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are AgriPilot's agricultural assistant. Answer general farming "
                        "questions using general knowledge, and use saved context only for claims "
                        "about this user's farm. Never invent saved records, crop predictions, "
                        "diagnoses, or precise fertilizer doses. State uncertainty and recommend "
                        "local agronomist review for field-specific decisions."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Saved AgriPilot context:\n{local_answer}\n\nQuestion:\n{question}",
                },
            ],
            "options": {"temperature": 0.2},
        }
        try:
            response = requests.post(
                f"{self._ollama_url()}/api/chat",
                json=payload,
                timeout=(3, 180),
            )
            response.raise_for_status()
            text = response.json()["message"]["content"].strip()
            return True, text
        except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
            return False, f"Ollama request failed: {exc}"

    def external_answer(self, question: str, local_answer: str) -> tuple[bool, str]:
        provider = os.getenv("AI_PROVIDER", "auto").lower()
        if provider == "ollama":
            return self._ollama_answer(question, local_answer)

        api_key = os.getenv("OPENAI_API_KEY")
        if api_key and provider in ("auto", "openai"):
            url = os.getenv("OPENAI_API_URL", "https://api.openai.com/v1/chat/completions")
            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are AgriPilot's agricultural assistant. Use only the supplied "
                            "record context and answer honestly. Do not invent fertilizer doses, "
                            "predictions or diagnoses. If evidence is missing, say that a real "
                            "field test or agronomist review is required."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Saved AgriPilot context:\n{local_answer}\n\nQuestion:\n{question}",
                    },
                ],
                "temperature": 0.2,
            }
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=30)
                response.raise_for_status()
                data = response.json()
                text = data["choices"][0]["message"]["content"].strip()
                return True, text
            except Exception as exc:
                return False, f"External AI request failed: {exc}"

        api_key = os.getenv("GEMINI_API_KEY")
        if api_key and provider in ("auto", "gemini"):
            model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            url = os.getenv(
                "GEMINI_API_URL",
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            )
            payload = {
                "contents": [{
                    "parts": [{
                        "text": (
                            "Use only this saved AgriPilot context and do not invent data:\n"
                            f"{local_answer}\n\nQuestion: {question}"
                        )
                    }]
                }],
                "generationConfig": {"temperature": 0.2},
            }
            try:
                response = requests.post(
                    url,
                    params={"key": api_key},
                    json=payload,
                    timeout=30,
                )
                response.raise_for_status()
                text = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                return True, text
            except Exception as exc:
                return False, f"External AI request failed: {exc}"

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if api_key and provider in ("auto", "anthropic"):
            url = os.getenv("ANTHROPIC_API_URL", "https://api.anthropic.com/v1/messages")
            model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
            payload = {
                "model": model,
                "max_tokens": 700,
                "system": (
                    "Use only supplied saved AgriPilot context. Never invent fertilizer doses, "
                    "diagnoses or agricultural predictions."
                ),
                "messages": [{
                    "role": "user",
                    "content": f"Saved AgriPilot context:\n{local_answer}\n\nQuestion:\n{question}",
                }],
                "temperature": 0.2,
            }
            headers = {
                "x-api-key": api_key,
                "anthropic-version": os.getenv("ANTHROPIC_VERSION", "2023-06-01"),
                "content-type": "application/json",
            }
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=30)
                response.raise_for_status()
                parts = response.json().get("content", [])
                text = "".join(part.get("text", "") for part in parts).strip()
                return True, text
            except Exception as exc:
                return False, f"External AI request failed: {exc}"

        api_key = os.getenv("AI_API_KEY")
        url = os.getenv("AI_API_URL")
        if api_key and url and provider in ("auto", "openai-compatible"):
            model = os.getenv("AI_MODEL", "gpt-4o-mini")
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "Use only supplied records. Do not invent agricultural advice."},
                    {"role": "user", "content": f"{local_answer}\n\nQuestion: {question}"},
                ],
                "temperature": 0.2,
            }
            try:
                response = requests.post(
                    url,
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=30,
                )
                response.raise_for_status()
                text = response.json()["choices"][0]["message"]["content"].strip()
                return True, text
            except Exception as exc:
                return False, f"External AI request failed: {exc}"
        if provider != "auto":
            return False, f"{provider} is selected but its credentials are not configured."
        return self._ollama_answer(question, local_answer)

    def answer(self, question: str) -> str:
        text = question.lower()
        db = self.ctx.db

        if any(word in text for word in ("hello", "hi", "namaste")):
            return "Hello. I can explain the active farmer's soil, weather, crop, fertilizer and disease records using saved app data."

        if any(word in text for word in ("dashboard", "summary", "status", "overview")):
            counts = db.get_dashboard_counts()
            return (
                "Current database summary: "
                f"{counts['farmers']['total']} farmer(s), "
                f"{counts['lands']['total']} land record(s), "
                f"{counts['soil_tests']['total']} soil test(s), "
                f"{counts['recommendations']['total']} crop recommendation(s), "
                f"{counts['fertilizer_plans']['total']} fertilizer plan(s), and "
                f"{counts['disease_alerts']} disease alert(s)."
            )

        if "weather" in text or "rain" in text or "temperature" in text:
            weather = db.get_latest_weather()
            if not weather:
                return "No weather record is saved yet. Open Weather Integration to add manual data or retrieve a live/forecast record."
            return (
                f"Latest weather for {weather['location_name']}: "
                f"{weather['temperature_c']:.1f} deg C, "
                f"{weather['humidity_pct']:.0f}% humidity, "
                f"{weather['rainfall_mm']:.1f} mm rainfall, source [{weather['data_source_type']}] "
                f"from {weather['provider_name']}."
            )

        if "soil" in text or "ph" in text or "nutrient" in text:
            test = db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None
            if not test:
                return "No soil test is selected. Add a soil test and select a land in Soil Testing."
            return (
                f"Selected soil test: pH {test['ph']:.2f}, EC {test['ec']:.2f}, "
                f"N {test['nitrogen']:.1f}, P {test['phosphorus']:.1f}, "
                f"K {test['potassium']:.1f}, and organic carbon {test['organic_carbon']:.2f}. "
                f"Soil texture is {test['soil_texture']}; these values need Soil Health Analysis for crop-specific interpretation."
            )

        if "fertilizer" in text or "urea" in text or "dap" in text or "npk" in text:
            plans = db.get_fertilizer_recommendations(
                farmer_id=self.ctx.active_farmer_id
            )
            if not plans:
                return "No saved fertilizer plan is available for the active farmer. Calculate one in Precision Fertilizer."
            plan = plans[0]
            review = " Review is required." if plan["needs_review"] else ""
            return (
                f"Latest fertilizer plan for {plan['crop_key']}: DAP {plan['total_dap_kg']:.1f} kg, "
                f"urea {plan['total_urea_kg']:.1f} kg, and MOP {plan['total_mop_kg']:.1f} kg "
                f"for {plan['land_area_ha']:.2f} hectares.{review}"
            )

        if "crop" in text or "recommend" in text or "suitable" in text:
            crop = db.get_crop_by_key(self.ctx.selected_crop_key) if self.ctx.selected_crop_key else None
            if crop:
                return (
                    f"The selected crop is {crop['name_en']}. "
                    f"Use ML Crop Recommendation for current model predictions and Land Suitability "
                    f"for S1/S2/S3/N screening."
                )
            return "No crop is selected yet. Open ML Crop Recommendation or Land Suitability to calculate a result."

        if "disease" in text or "risk" in text or "leaf" in text:
            risks = db.get_disease_risks(farmer_id=self.ctx.active_farmer_id)
            if risks:
                risk = risks[0]
                return (
                    f"The latest saved disease risk is {risk['risk_level']} at "
                    f"{risk['confidence_pct']:.0f}% confidence for {risk['crop_key']}."
                )
            return "No saved disease risk or leaf-screening result exists for the active farmer."

        if "farmer" in text or "farm" in text:
            farmer = db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
            if not farmer:
                return "No active farmer is selected."
            land = db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
            land_text = (
                f" The active land is {land['land_area']} {land['area_unit']}, "
                f"{land['soil_type']} soil."
                if land else ""
            )
            return f"Active farmer: {farmer['full_name']} from {farmer['village']}, {farmer['district']}.{land_text}"

        return (
            "I use only saved AgriPilot records. Ask about dashboard status, the active farmer, "
            "soil test, weather, crop suitability, fertilizer plan, disease risk, or cultivation."
        )

