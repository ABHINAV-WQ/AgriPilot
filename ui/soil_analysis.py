"""Module 4: Crop-Calibrated Soil Health Analysis."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from services.soil_analyzer import SEVERITY_COLORS, analyze_soil_health
from ui.widgets import CardFrame, MplCanvas, make_badge


class SoilAnalysisPage(QWidget):
    """Module 4: Soil Health Analysis with Green/Yellow/Orange/Red indicators & citations."""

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

        self.lbl_heading = QLabel("📊 Module 4: Soil Health Analysis & Remediation")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Control Bar (Auto-selected Soil Test + Target Crop Reference)
        ctrl_card = CardFrame("CreamCard")
        c_lay = QHBoxLayout(ctrl_card)
        c_lay.setContentsMargins(14, 10, 14, 10)
        c_lay.addWidget(QLabel("<b>Soil Test:</b>"))
        self.cmb_test = QComboBox()
        self.cmb_test.currentIndexChanged.connect(self._on_test_selected)
        c_lay.addWidget(self.cmb_test, 1)

        c_lay.addWidget(QLabel("<b>Crop / Reference Threshold:</b>"))
        self.cmb_crop_ref = QComboBox()
        self.cmb_crop_ref.currentIndexChanged.connect(self.run_analysis)
        c_lay.addWidget(self.cmb_crop_ref, 1)

        btn_next = QPushButton("Next: Land Suitability →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(5))
        c_lay.addWidget(btn_next)
        lay.addWidget(ctrl_card)

        # Legend + Overall Badge
        leg_row = QHBoxLayout()
        leg_row.addWidget(make_badge("GREEN: Acceptable", "Green"))
        leg_row.addWidget(make_badge("YELLOW: Attention Required", "Yellow"))
        leg_row.addWidget(make_badge("ORANGE: Moderate Concern", "Orange"))
        leg_row.addWidget(make_badge("RED: Serious Concern", "Red"))
        leg_row.addStretch()
        self.lbl_method = QLabel("")
        self.lbl_method.setStyleSheet("color: #475569; font-size: 11.5px;")
        leg_row.addWidget(self.lbl_method)
        lay.addLayout(leg_row)

        # Findings Table + Visual Status Chart
        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        tbl_card = CardFrame("AgriCard")
        t_lay = QVBoxLayout(tbl_card)
        t_lay.setContentsMargins(14, 12, 14, 12)
        t_title = QLabel("Parameter-by-Parameter Diagnosis, Reason & Reference")
        t_title.setObjectName("CardTitle")
        self.tbl_findings = QTableWidget(0, 6)
        self.tbl_findings.setHorizontalHeaderLabels([
            "Parameter", "Value", "Status", "Condition", "Reason", "Agronomic Reference"
        ])
        self.tbl_findings.horizontalHeader().setStretchLastSection(True)
        self.tbl_findings.setWordWrap(True)
        self.tbl_findings.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_findings.setMinimumHeight(250)
        t_lay.addWidget(t_title)
        t_lay.addWidget(self.tbl_findings)
        mid_row.addWidget(tbl_card, 2)

        chart_card = CardFrame("AgriCard")
        ch_lay = QVBoxLayout(chart_card)
        ch_lay.setContentsMargins(12, 10, 12, 10)
        ch_title = QLabel("Visual Health Status Score")
        ch_title.setObjectName("CardTitle")
        self.chart = MplCanvas(width=4.2, height=2.9, dpi=100)
        ch_lay.addWidget(ch_title)
        ch_lay.addWidget(self.chart)
        mid_row.addWidget(chart_card, 1)
        lay.addLayout(mid_row)

        # Limitations & Soil Improvement Cards
        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)

        lim_card = CardFrame("WarningBannerOrange")
        l_lay = QVBoxLayout(lim_card)
        l_lay.setContentsMargins(14, 12, 14, 12)
        l_lay.addWidget(QLabel("<b>⚠️ Identified Soil Limitations</b>"))
        self.lbl_limitations = QLabel("-")
        self.lbl_limitations.setWordWrap(True)
        l_lay.addWidget(self.lbl_limitations)
        bot_row.addWidget(lim_card, 1)

        imp_card = CardFrame("InfoBannerBlue")
        i_lay = QVBoxLayout(imp_card)
        i_lay.setContentsMargins(14, 12, 14, 12)
        i_lay.addWidget(QLabel("<b>🛠️ Recommended Soil Improvement Methods</b>"))
        self.lbl_improvements = QLabel("-")
        self.lbl_improvements.setWordWrap(True)
        i_lay.addWidget(self.lbl_improvements)
        bot_row.addWidget(imp_card, 1)

        lay.addLayout(bot_row)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _on_test_selected(self) -> None:
        tid = self.cmb_test.currentData()
        if tid is not None and tid != self.ctx.active_soil_test_id:
            self.ctx.set_soil_test(int(tid))
        else:
            self.run_analysis()

    def run_analysis(self) -> None:
        tid = self.cmb_test.currentData()
        if tid is None:
            return
        test = self.ctx.db.get_soil_test(int(tid))
        if not test:
            return

        crop_key = self.cmb_crop_ref.currentData()
        crop_rule = None
        if crop_key:
            for r in self.ctx.db.get_suitability_rules():
                if r["crop_key"] == crop_key:
                    crop_rule = r
                    break

        res = analyze_soil_health(test, crop_rule=crop_rule)
        self.lbl_method.setText(f"Method: {res['method_note'][:85]}...")
        findings = res["findings"]
        self.tbl_findings.setRowCount(len(findings))
        for i, f in enumerate(findings):
            self.tbl_findings.setItem(i, 0, QTableWidgetItem(f["parameter"]))
            self.tbl_findings.setItem(i, 1, QTableWidgetItem(f["value_str"]))
            badge = make_badge(f["status_color"].upper(), f["status_color"])
            self.tbl_findings.setCellWidget(i, 2, badge)
            self.tbl_findings.setItem(i, 3, QTableWidgetItem(f["condition_label"]))
            self.tbl_findings.setItem(i, 4, QTableWidgetItem(f["reason"]))
            self.tbl_findings.setItem(i, 5, QTableWidgetItem(f["reference"]))
        self.tbl_findings.resizeColumnsToContents()
        self.tbl_findings.resizeRowsToContents()

        self.lbl_limitations.setText("• " + "\n• ".join(res["limitations"]))
        self.lbl_improvements.setText("• " + "\n• ".join(res["improvements"]))

        # Chart: parameter health score bar
        score_map = {"Green": 100, "Yellow": 68, "Orange": 40, "Red": 18}
        ax = self.chart.ax
        ax.clear()
        names = [f["parameter"].split(" ")[0] for f in findings]
        vals = [score_map.get(f["status_color"], 50) for f in findings]
        cols = [SEVERITY_COLORS.get(f["status_color"], "#2E7D32") for f in findings]
        ax.barh(names[::-1], vals[::-1], color=cols[::-1])
        ax.set_xlim(0, 110)
        ax.set_xlabel("Health Index (100 = Optimal)", fontsize=8)
        ax.tick_params(labelsize=8)
        ax.grid(axis="x", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"📊 {self.ctx.translator.tr('nav_soil_analysis')}")

    def refresh(self) -> None:
        self.cmb_test.blockSignals(True)
        self.cmb_test.clear()
        for t in self.ctx.db.get_soil_tests():
            self.cmb_test.addItem(f"Test #{t['test_id']} — {t['land_id']} ({t['test_date']})", t["test_id"])
        if self.ctx.active_soil_test_id:
            idx = self.cmb_test.findData(self.ctx.active_soil_test_id)
            if idx >= 0:
                self.cmb_test.setCurrentIndex(idx)
        self.cmb_test.blockSignals(False)

        self.cmb_crop_ref.blockSignals(True)
        prev = self.cmb_crop_ref.currentData() or self.ctx.selected_crop_key
        self.cmb_crop_ref.clear()
        self.cmb_crop_ref.addItem("ICAR General Reference (No crop selected)", None)
        for c in self.ctx.db.get_crops():
            self.cmb_crop_ref.addItem(f"{c['name_en']} ({c['name_te']})", c["crop_key"])
        if prev:
            idx = self.cmb_crop_ref.findData(prev)
            if idx >= 0:
                self.cmb_crop_ref.setCurrentIndex(idx)
        self.cmb_crop_ref.blockSignals(False)
        self.run_analysis()
