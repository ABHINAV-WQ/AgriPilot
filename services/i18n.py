"""Internationalization and shared application context."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtCore import QObject, Signal
from services.languages import LANGUAGES


BASE_DIR = Path(__file__).resolve().parent.parent
TRANSLATIONS_DIR = BASE_DIR / "translations"


class Translator(QObject):
    """Loads translation resources and notifies UI widgets on language change."""

    language_changed = Signal(str)

    def __init__(self, default_lang: str = "en") -> None:
        super().__init__()
        self._lang = default_lang
        self._bundles: Dict[str, Dict[str, str]] = {}
        self.reload()

    def reload(self) -> None:
        for code in LANGUAGES:
            path = TRANSLATIONS_DIR / f"{code}.json"
            if path.exists():
                self._bundles[code] = json.loads(path.read_text(encoding="utf-8"))
            else:
                self._bundles[code] = {}

    @property
    def language(self) -> str:
        return self._lang

    def set_language(self, lang: str) -> None:
        if lang not in LANGUAGES:
            lang = "en"
        if lang != self._lang:
            self._lang = lang
            self.language_changed.emit(lang)

    def tr(self, key: str, default: Optional[str] = None) -> str:
        bundle = self._bundles.get(self._lang, {})
        if key in bundle:
            return bundle[key]
        en_bundle = self._bundles.get("en", {})
        return en_bundle.get(key, default if default is not None else key)

    def coverage(self, lang: Optional[str] = None) -> float:
        code = lang or self._lang
        en_keys = set(self._bundles.get("en", {}).keys())
        if not en_keys:
            return 0.0
        local_keys = set(self._bundles.get(code, {}).keys())
        return round(len(en_keys & local_keys) / len(en_keys) * 100.0, 1)


class AppContext(QObject):
    """Shared workflow state passed automatically across all 12 AgriPilot modules."""

    context_changed = Signal()
    navigate_requested = Signal(int)

    def __init__(self, db_manager: Any, translator: Translator) -> None:
        super().__init__()
        self.db = db_manager
        self.translator = translator
        self.active_farmer_id: Optional[str] = None
        self.active_land_id: Optional[str] = None
        self.active_soil_test_id: Optional[int] = None
        self.selected_crop_key: Optional[str] = None
        self.active_weather_id: Optional[int] = None
        self.last_suitability_results: list = []
        self.last_crop_rec_id: Optional[int] = None
        self.last_fert_rec_id: Optional[int] = None
        self.last_disease_risk_id: Optional[int] = None
        self.last_disease_image_id: Optional[int] = None
        self._load_initial_context()

    def _load_initial_context(self) -> None:
        farmers = self.db.get_farmers()
        if farmers:
            self.active_farmer_id = farmers[0]["farmer_id"]
            lands = self.db.get_lands(self.active_farmer_id)
            if lands:
                self.active_land_id = lands[0]["land_id"]
                tests = self.db.get_soil_tests(land_id=self.active_land_id)
                if tests:
                    self.active_soil_test_id = tests[0]["test_id"]
        weather = self.db.get_latest_weather()
        if weather:
            self.active_weather_id = weather["weather_id"]

    def set_farmer(self, farmer_id: Optional[str]) -> None:
        self.active_farmer_id = farmer_id
        lands = self.db.get_lands(farmer_id) if farmer_id else []
        self.active_land_id = lands[0]["land_id"] if lands else None
        tests = self.db.get_soil_tests(land_id=self.active_land_id) if self.active_land_id else []
        self.active_soil_test_id = tests[0]["test_id"] if tests else None
        self.context_changed.emit()

    def set_land(self, land_id: Optional[str]) -> None:
        self.active_land_id = land_id
        if land_id:
            land = self.db.get_land(land_id)
            if land:
                self.active_farmer_id = land["farmer_id"]
            tests = self.db.get_soil_tests(land_id=land_id)
            self.active_soil_test_id = tests[0]["test_id"] if tests else None
        else:
            self.active_soil_test_id = None
        self.context_changed.emit()

    def set_soil_test(self, test_id: Optional[int]) -> None:
        self.active_soil_test_id = test_id
        self.context_changed.emit()

    def set_selected_crop(self, crop_key: Optional[str]) -> None:
        self.selected_crop_key = crop_key
        self.context_changed.emit()

    def set_weather_id(self, weather_id: Optional[int]) -> None:
        self.active_weather_id = weather_id
        self.context_changed.emit()

    def notify_update(self) -> None:
        self.context_changed.emit()

    def go_to_page(self, index: int) -> None:
        self.navigate_requested.emit(index)
