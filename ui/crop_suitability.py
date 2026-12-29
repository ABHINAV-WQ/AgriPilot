"""Module 5: Crop-Specific Land Suitability Evaluation (S1 / S2 / S3 / N)."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from services.soil_analyzer import evaluate_land_suitability
from ui.widgets import CardFrame, MplCanvas, load_pixmap, make_badge


CLASS_BADGE_COLOR = {
    "S1": "Green",
    "S2": "Yellow",
    "S3": "Orange",
    "N": "Red",
}


class CropSuitabilityPage(QWidget):
    """Module 5: Evaluates S1/S2/S3/N land suitability across all catalog crops."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._build_ui()
        self.ctx.context_changed.connect(self.refresh)
        self.ctx.translator.language_changed.connect(self.retranslate)
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 16, 18, 18)
        lay.setSpacing(14)

        self.lbl_heading = QLabel("✅ Module 5: Crop-Specific Land Suitability Screening")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Disclaimer Banner (Honesty Requirement)
        disc = QLabel(
            "ℹ️ Configurable Screening Evaluation (NBSS&LUP / Sys et al. 1993 agronomic bounds). "
            "This score is a software screening aid and NOT an official FAO field land evaluation survey."
        )
        disc.setObjectName("DemoBanner")
        disc.setWordWrap(True)
        lay.addWidget(disc)

        # Controls
        ctrl = CardFrame("CreamCard")
        c_lay = QHBoxLayout(ctrl)
        c_lay.setContentsMargins(14, 10, 14, 10)
        c_lay.addWidget(QLabel("<b>Active Land & Soil:</b>"))
        self.lbl_context = QLabel("-")
        c_lay.addWidget(self.lbl_context, 1)

        c_lay.addWidget(QLabel("<b>Target Season:</b>"))
        self.cmb_season = QComboBox()
        self.cmb_season.addItems(["Kharif", "Rabi", "Summer", "Annual"])
        self.cmb_season.currentTextChanged.connect(self.evaluate)
        c_lay.addWidget(self.cmb_season)

        btn_eval = QPushButton("Evaluate Suitability")
        btn_eval.setObjectName("PrimaryBtn")
        btn_eval.clicked.connect(self.evaluate)
        btn_next = QPushButton("Next: ML Crop Recommendation →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(6))
        c_lay.addWidget(btn_eval)
        c_lay.addWidget(btn_next)
        lay.addWidget(ctrl)

        # Comparison Chart
        chart_card = CardFrame("AgriCard")
        ch_lay = QVBoxLayout(chart_card)
        ch_lay.setContentsMargins(12, 10, 12, 10)
        ch_title = QLabel("Crop Suitability Comparison Score (%)")
        ch_title.setObjectName("CardTitle")
        self.chart = MplCanvas(width=7.0, height=2.4, dpi=100)
        ch_lay.addWidget(ch_title)
        ch_lay.addWidget(self.chart)
        lay.addWidget(chart_card)

        # Crop Cards Grid
        self.cards_grid = QGridLayout()
        self.cards_grid.setSpacing(12)
        lay.addLayout(self.cards_grid)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def evaluate(self) -> None:
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        test = self.ctx.db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None
        if not land or not test:
            self.ctx.last_suitability_results = []
            self.lbl_context.setText("Select a Land and Soil Test in Modules 2 & 3 first.")
            self._show_empty_chart(
                "Add or select a farmer and land in Modules 1–2, then record or select a soil test in Module 3.\n"
                "Return here and click Evaluate Suitability."
            )
            return

        weather = self.ctx.db.get_latest_weather()
        season = self.cmb_season.currentText()
        rules = self.ctx.db.get_suitability_rules()
        results = evaluate_land_suitability(land, test, weather, season, rules)
        self.ctx.last_suitability_results = results

        w_str = f"{weather['temperature_c']:.1f}°C, {weather['rainfall_mm']:.0f}mm" if weather else "Default Baseline"
        self.lbl_context.setText(
            f"{land['land_id']} ({land['soil_type']}, {'Irrigated' if land['irrigation_available'] else 'Rainfed'}) | "
            f"pH {test['ph']:.1f}, EC {test['ec']:.2f}, Depth {test['soil_depth_cm']:.0f}cm | Weather: {w_str}"
        )

        # Chart
        ax = self.chart.ax
        ax.clear()
        ax.set_axis_on()
        names = [r["name_en"].split(" ")[0] for r in results]
        scores = [r["score"] for r in results]
        color_map = {"S1": "#2E7D32", "S2": "#FBC02D", "S3": "#EF6C00", "N": "#C62828"}
        cols = [color_map.get(r["suitability_class"], "#2E7D32") for r in results]
        bars = ax.bar(names, scores, color=cols)
        ax.set_ylim(0, 112)
        ax.set_ylabel("Screening Score (%)", fontsize=8)
        ax.tick_params(axis="x", labelsize=8.5, rotation=20)
        for b, r in zip(bars, results):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2, r["suitability_class"], ha="center", fontsize=8, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

        # Cards
        for idx, r in enumerate(results):
            card = CardFrame("AgriCard")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(12, 10, 12, 10)
            c_lay.setSpacing(6)

            top = QHBoxLayout()
            img = QLabel()
            img.setPixmap(load_pixmap(r["image_path"], 110, 72))
            top.addWidget(img)

            title_col = QVBoxLayout()
            lbl_name = QLabel(f"<b>{r['name_en']}</b><br><span style='color:#475569;'>{r['name_te']}</span>")
            badge_col = CLASS_BADGE_COLOR.get(r["suitability_class"], "Blue")
            grade_lbl = {
                "S1": "S1 – Highly Suitable",
                "S2": "S2 – Moderately Suitable",
                "S3": "S3 – Marginally Suitable",
                "N": "N – Not Suitable",
            }[r["suitability_class"]]
            badge = make_badge(f"{grade_lbl} ({r['score']:.0f}%)", badge_col)
            title_col.addWidget(lbl_name)
            title_col.addWidget(badge)
            top.addLayout(title_col, 1)
            c_lay.addLayout(top)

            factors_str = " | ".join(f"{k}: <b>{v}</b>" for k, v in r["factor_grades"].items())
            lbl_factors = QLabel(factors_str)
            lbl_factors.setWordWrap(True)
            lbl_factors.setStyleSheet("font-size: 11px; color: #334155;")
            c_lay.addWidget(lbl_factors)

            lbl_reasons = QLabel(
                f"<b>Factors:</b> {'; '.join(r['reasons'][:2])}<br>"
                f"<b>Varieties:</b> {', '.join(r['varieties'][:2])}<br>"
                f"<i>Source: {r['agronomic_source']}</i>"
            )
            lbl_reasons.setWordWrap(True)
            lbl_reasons.setStyleSheet("font-size: 11px; color: #475569;")
            c_lay.addWidget(lbl_reasons)

            is_sel = self.ctx.selected_crop_key == r["crop_key"]
            btn_sel = QPushButton("✓ Selected Crop" if is_sel else f"Select {r['name_en'].split(' ')[0]}")
            btn_sel.setObjectName("PrimaryBtn" if is_sel else "SecondaryBtn")
            btn_sel.clicked.connect(lambda _=False, ck=r["crop_key"]: self._select_crop(ck))
            c_lay.addWidget(btn_sel)

            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _show_empty_chart(self, message: str) -> None:
        ax = self.chart.ax
        ax.clear()
        ax.set_axis_off()
        ax.text(
            0.5,
            0.62,
            "Suitability chart is waiting for land and soil data",
            ha="center",
            va="center",
            fontsize=12,
            fontweight="bold",
            color="#1B5E20",
            transform=ax.transAxes,
        )
        ax.text(
            0.5,
            0.42,
            message,
            ha="center",
            va="center",
            fontsize=10,
            color="#475569",
            linespacing=1.6,
            transform=ax.transAxes,
        )
        self.chart.fig.tight_layout()
        self.chart.draw()

    def _select_crop(self, crop_key: str) -> None:
        self.ctx.set_selected_crop(crop_key)

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"✅ {self.ctx.translator.tr('nav_suitability')}")

    def refresh(self) -> None:
        self.evaluate()
