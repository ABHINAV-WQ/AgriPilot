"""Module 7: Precision Fertilizer Recommendation & Visual Nutrient Calculator."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.fertilizer_engine import calculate_fertilizer_plan
from services.i18n import AppContext
from ui.widgets import CardFrame, MplCanvas, load_pixmap


class FertilizerPage(QWidget):
    """Module 7: Precision Fertilizer Calculator with DAP-N subtraction & split schedule."""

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

        self.lbl_heading = QLabel("🧺 Module 7: Precision Fertilizer Recommendation")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Visual Header Banner with Fertilizer Bags
        hdr = CardFrame("CreamCard")
        h_lay = QHBoxLayout(hdr)
        h_lay.setContentsMargins(14, 10, 14, 10)
        bag_img = QLabel()
        bag_img.setPixmap(load_pixmap("assets/illustrations/fertilizer_bags.png", 320, 115))
        h_lay.addWidget(bag_img)
        h_txt = QLabel(
            "<b>Verified Fertilizer Grades & Calculation Rule:</b><br>"
            "• <b>Urea:</b> 46% N &nbsp;|&nbsp; <b>DAP:</b> 18% N &amp; 46% P₂O₅ &nbsp;|&nbsp; <b>MOP:</b> 60% K₂O<br>"
            "• <b>Rule:</b> Nitrogen supplied by DAP is subtracted before calculating Urea. "
            "If DAP supplies more N than the crop target, a mandatory review warning is displayed."
        )
        h_txt.setWordWrap(True)
        h_lay.addWidget(h_txt, 1)
        lay.addWidget(hdr)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Left Inputs Card
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Crop, Area & Soil Inputs (Auto-synced)")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(7)
        self.cmb_crop = QComboBox()
        self.cmb_crop.currentIndexChanged.connect(self._populate_crop_presets)
        self.cmb_preset = QComboBox()
        self.cmb_stage = QComboBox()
        self.cmb_stage.addItems([
            "Full Season Plan",
            "Basal (Sowing / Transplanting)",
            "Vegetative / Tillering",
            "Flowering / Panicle Initiation",
        ])
        self.sp_area_ha = QDoubleSpinBox(); self.sp_area_ha.setRange(0.05, 500.0); self.sp_area_ha.setDecimals(3); self.sp_area_ha.setValue(1.0); self.sp_area_ha.setSuffix(" ha")
        self.sp_soil_n = QDoubleSpinBox(); self.sp_soil_n.setRange(0.0, 1000.0); self.sp_soil_n.setValue(220.0); self.sp_soil_n.setSuffix(" kg/ha")
        self.sp_soil_p = QDoubleSpinBox(); self.sp_soil_p.setRange(0.0, 300.0); self.sp_soil_p.setValue(16.0); self.sp_soil_p.setSuffix(" kg/ha")
        self.sp_soil_k = QDoubleSpinBox(); self.sp_soil_k.setRange(0.0, 1000.0); self.sp_soil_k.setValue(195.0); self.sp_soil_k.setSuffix(" kg/ha")
        self.sp_target_yield = QDoubleSpinBox(); self.sp_target_yield.setRange(0.0, 1500.0); self.sp_target_yield.setValue(0.0); self.sp_target_yield.setSuffix(" q/ha (0=default)")

        form.addRow("Selected Crop*:", self.cmb_crop)
        form.addRow("Region/Season/Variety:", self.cmb_preset)
        form.addRow("Growth Stage:", self.cmb_stage)
        form.addRow("Registered Land Area:", self.sp_area_ha)
        form.addRow("Soil Test N:", self.sp_soil_n)
        form.addRow("Soil Test P:", self.sp_soil_p)
        form.addRow("Soil Test K:", self.sp_soil_k)
        form.addRow("Target Yield (Optional):", self.sp_target_yield)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_calc = QPushButton("Calculate & Save Plan")
        btn_calc.setObjectName("PrimaryBtn")
        btn_calc.clicked.connect(self._calculate_and_save)
        btn_next = QPushButton("Next: Weather Integration →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(8))
        btn_row.addWidget(btn_calc)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        top_row.addWidget(form_card, 1)

        # Right Results + Chart Card
        res_card = CardFrame("AgriCard")
        r_lay = QVBoxLayout(res_card)
        r_lay.setContentsMargins(16, 14, 16, 14)
        r_title = QLabel("Calculated Precision Fertilizer Plan")
        r_title.setObjectName("CardTitle")
        r_lay.addWidget(r_title)

        self.warn_box = QLabel("")
        self.warn_box.setWordWrap(True)
        self.warn_box.setStyleSheet(
            "background-color: #FFEBEE; color: #B71C1C; border: 1.5px solid #EF9A9A; "
            "border-radius: 8px; padding: 8px; font-weight: 700;"
        )
        self.warn_box.hide()
        r_lay.addWidget(self.warn_box)

        self.lbl_summary = QLabel("Click 'Calculate & Save Plan' to compute DAP, Urea & MOP quantities.")
        self.lbl_summary.setWordWrap(True)
        self.lbl_summary.setStyleSheet("font-size: 13px; color: #1E293B;")
        r_lay.addWidget(self.lbl_summary)

        self.chart = MplCanvas(width=5.2, height=2.6, dpi=100)
        r_lay.addWidget(self.chart)
        top_row.addWidget(res_card, 1)
        lay.addLayout(top_row)

        # Split Application Schedule Table
        sch_card = CardFrame("AgriCard")
        s_lay = QVBoxLayout(sch_card)
        s_lay.setContentsMargins(14, 12, 14, 12)
        s_title = QLabel("Split Application Schedule (Total for Registered Land Area)")
        s_title.setObjectName("CardTitle")
        self.tbl_split = QTableWidget(0, 5)
        self.tbl_split.setHorizontalHeaderLabels(["Application Stage", "When to Apply", "DAP (kg)", "Urea (kg)", "MOP (kg)"])
        self.tbl_split.horizontalHeader().setStretchLastSection(True)
        self.tbl_split.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_split.setMinimumHeight(140)
        s_lay.addWidget(s_title)
        s_lay.addWidget(self.tbl_split)

        self.lbl_source = QLabel("")
        self.lbl_source.setWordWrap(True)
        self.lbl_source.setStyleSheet("color: #475569; font-size: 11.5px;")
        s_lay.addWidget(self.lbl_source)
        lay.addWidget(sch_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _populate_crop_presets(self) -> None:
        crop_key = self.cmb_crop.currentData()
        self.cmb_preset.clear()
        if not crop_key:
            return
        reqs = self.ctx.db.get_crop_requirements(crop_key)
        for req in reqs:
            label = f"{req['season']} | {req['variety']} | {req['region']} (N:{req['required_n_kg_ha']}, P:{req['required_p2o5_kg_ha']}, K:{req['required_k2o_kg_ha']})"
            self.cmb_preset.addItem(label, req)

    def _calculate_and_save(self) -> None:
        req = self.cmb_preset.currentData()
        if not req:
            QMessageBox.warning(self, "Missing Reference", "No crop requirement record found for selected crop.")
            return

        target_y = self.sp_target_yield.value() or None
        plan = calculate_fertilizer_plan(
            crop_req=req,
            soil_n=self.sp_soil_n.value(),
            soil_p=self.sp_soil_p.value(),
            soil_k=self.sp_soil_k.value(),
            land_area_ha=self.sp_area_ha.value(),
            growth_stage=self.cmb_stage.currentText(),
            target_yield_q_ha=target_y,
        )

        if plan["needs_review"]:
            self.warn_box.setText(f"⚠️ {plan['warning_message']}")
            self.warn_box.show()
        else:
            self.warn_box.hide()

        self.lbl_summary.setText(
            f"<b>Soil Ratings:</b> N={plan['soil_ratings']['N']}, P={plan['soil_ratings']['P']}, K={plan['soil_ratings']['K']}<br>"
            f"<b>Soil-Adjusted Target (kg/ha):</b> N={plan['adj_n_kg_ha']:.1f}, P₂O₅={plan['adj_p2o5_kg_ha']:.1f}, K₂O={plan['adj_k2o_kg_ha']:.1f}<br>"
            f"<b>Per Hectare Dose:</b> DAP = <b>{plan['dap_kg_ha']:.1f} kg/ha</b> (supplies {plan['n_from_dap_kg_ha']:.1f} kg N/ha) | "
            f"Urea = <b>{plan['urea_kg_ha']:.1f} kg/ha</b> | MOP = <b>{plan['mop_kg_ha']:.1f} kg/ha</b><br>"
            f"<b>Total for {plan['land_area_ha']:.3f} ha:</b> "
            f"DAP <b>{plan['total_dap_kg']:.1f} kg</b> ({plan['bags']['dap_50kg']:.2f} x 50kg bags) | "
            f"Urea <b>{plan['total_urea_kg']:.1f} kg</b> ({plan['bags']['urea_45kg']:.2f} x 45kg bags) | "
            f"MOP <b>{plan['total_mop_kg']:.1f} kg</b> ({plan['bags']['mop_50kg']:.2f} x 50kg bags)"
        )
        self.lbl_source.setText(f"Source & Guidance: {plan['source_reference']}")

        # Split schedule table
        splits = plan["split_schedule"]
        self.tbl_split.setRowCount(len(splits))
        for i, row in enumerate(splits):
            self.tbl_split.setItem(i, 0, QTableWidgetItem(row["stage"]))
            self.tbl_split.setItem(i, 1, QTableWidgetItem(row["timing"]))
            self.tbl_split.setItem(i, 2, QTableWidgetItem(f"{row['dap_kg']:.1f}"))
            self.tbl_split.setItem(i, 3, QTableWidgetItem(f"{row['urea_kg']:.1f}"))
            self.tbl_split.setItem(i, 4, QTableWidgetItem(f"{row['mop_kg']:.1f}"))
        self.tbl_split.resizeColumnsToContents()

        # Chart: Target vs Soil-Adjusted vs Fertilizer Dose
        ax = self.chart.ax
        ax.clear()
        cats = ["Adj N", "Adj P2O5", "Adj K2O", "DAP", "Urea", "MOP"]
        vals = [
            plan["adj_n_kg_ha"], plan["adj_p2o5_kg_ha"], plan["adj_k2o_kg_ha"],
            plan["dap_kg_ha"], plan["urea_kg_ha"], plan["mop_kg_ha"],
        ]
        cols = ["#43A047", "#66BB6A", "#81C784", "#EF6C00", "#0288D1", "#C62828"]
        bars = ax.bar(cats, vals, color=cols)
        ax.set_ylabel("kg / hectare", fontsize=8)
        ax.tick_params(labelsize=8)
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 2, f"{h:.0f}", ha="center", fontsize=8)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

        if self.ctx.active_farmer_id and self.ctx.active_land_id:
            fid = self.ctx.db.save_fertilizer_recommendation({
                "farmer_id": self.ctx.active_farmer_id,
                "land_id": self.ctx.active_land_id,
                "soil_test_id": self.ctx.active_soil_test_id,
                **plan,
                "is_demo": 0,
            })
            self.ctx.last_fert_rec_id = fid
            self.ctx.set_selected_crop(plan["crop_key"])

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🧺 {self.ctx.translator.tr('nav_fertilizer')}")

    def refresh(self) -> None:
        self.cmb_crop.blockSignals(True)
        prev = self.ctx.selected_crop_key or self.cmb_crop.currentData()
        self.cmb_crop.clear()
        for c in self.ctx.db.get_crops():
            self.cmb_crop.addItem(f"{c['name_en']} ({c['name_te']})", c["crop_key"])
        if prev:
            idx = self.cmb_crop.findData(prev)
            if idx >= 0:
                self.cmb_crop.setCurrentIndex(idx)
        self.cmb_crop.blockSignals(False)
        self._populate_crop_presets()

        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        if land:
            self.sp_area_ha.setValue(float(land["area_hectares"]))
        test = self.ctx.db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None
        if test:
            self.sp_soil_n.setValue(float(test["nitrogen"]))
            self.sp_soil_p.setValue(float(test["phosphorus"]))
            self.sp_soil_k.setValue(float(test["potassium"]))
