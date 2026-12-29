from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from database.db_manager import DatabaseManager
from services.i18n import AppContext, Translator
from ui.crop_suitability import CropSuitabilityPage


def test_missing_land_or_soil_shows_actionable_chart_empty_state(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    db = DatabaseManager(db_path=tmp_path / "suitability-ui.db")
    ctx = AppContext(db, Translator(default_lang="en"))
    ctx.active_land_id = None
    ctx.active_soil_test_id = None

    page = CropSuitabilityPage(ctx)
    try:
        assert not ctx.last_suitability_results
        assert "Modules 2 & 3" in page.lbl_context.text()
        assert page.chart.ax.axison is False
        chart_text = "\n".join(text.get_text() for text in page.chart.ax.texts)
        assert "Add or select a farmer and land" in chart_text
        assert "click Evaluate Suitability" in chart_text
    finally:
        page.close()
        app.processEvents()
