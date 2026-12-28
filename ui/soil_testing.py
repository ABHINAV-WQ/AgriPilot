"""Module 3: Soil Laboratory Test Entry & Visual Nutrient Gauges."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from services.soil_analyzer import analyze_soil_health
from services.soil_ocr import extract_soil_report_draft
from services.soilgrids_service import fetch_soilgrids_reference
from ui.widgets import CardFrame, MplCanvas, NutrientGaugeWidget, load_pixmap, make_badge


class SoilTestingPage(QWidget):
    """Module 3: Soil Laboratory Test Entry, Reference Attachment & Nutrient Charts."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._attachment_path = ""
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

        self.lbl_heading = QLabel("🧪 Module 3: Soil Laboratory Test Entry & Nutrient Gauges")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Visual Lab Workflow Diagram
        diag_card = CardFrame("CreamCard")
        d_lay = QHBoxLayout(diag_card)
        d_lay.setContentsMargins(14, 10, 14, 10)
        img_lbl = QLabel()
        img_lbl.setPixmap(load_pixmap("assets/illustrations/soil_lab_workflow.png", 400, 120))
        d_lay.addWidget(img_lbl)
        d_txt = QLabel(
            "<b>Standard Soil Testing Workflow</b><br>"
            "Enter laboratory values below for the active Land parcel. Optional report images/PDFs "
            "can be attached strictly for manual reference (automatic OCR extraction is not enabled)."
        )
        d_txt.setWordWrap(True)
        d_lay.addWidget(d_txt, 1)
        lay.addWidget(diag_card)

        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        # Left Entry Form
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Laboratory Test Parameters")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(7)
        self.cmb_land = QComboBox()
        self.sp_ph = QDoubleSpinBox(); self.sp_ph.setRange(2.0, 12.0); self.sp_ph.setDecimals(2); self.sp_ph.setValue(6.6)
        self.sp_ec = QDoubleSpinBox(); self.sp_ec.setRange(0.0, 20.0); self.sp_ec.setDecimals(2); self.sp_ec.setValue(0.75); self.sp_ec.setSuffix(" dS/m")
        self.sp_n = QDoubleSpinBox(); self.sp_n.setRange(0.0, 1000.0); self.sp_n.setValue(220.0); self.sp_n.setSuffix(" kg/ha")
        self.sp_p = QDoubleSpinBox(); self.sp_p.setRange(0.0, 300.0); self.sp_p.setValue(16.0); self.sp_p.setSuffix(" kg/ha")
        self.sp_k = QDoubleSpinBox(); self.sp_k.setRange(0.0, 1000.0); self.sp_k.setValue(195.0); self.sp_k.setSuffix(" kg/ha")
        self.sp_oc = QDoubleSpinBox(); self.sp_oc.setRange(0.0, 5.0); self.sp_oc.setDecimals(2); self.sp_oc.setValue(0.55); self.sp_oc.setSuffix(" %")
        self.cmb_texture = QComboBox()
        self.cmb_texture.addItems(["Clay Loam", "Loam", "Sandy Loam", "Clay", "Silty Clay", "Sandy Clay Loam", "Silt Loam"])
        self.sp_depth = QDoubleSpinBox(); self.sp_depth.setRange(10.0, 250.0); self.sp_depth.setValue(75.0); self.sp_depth.setSuffix(" cm")
        self.cmb_drainage = QComboBox()
        self.cmb_drainage.addItems(["Well Drained", "Moderately Drained", "Poorly Drained"])

        self.sp_s = QDoubleSpinBox(); self.sp_s.setRange(0.0, 200.0); self.sp_s.setValue(12.0); self.sp_s.setSuffix(" ppm")
        self.sp_zn = QDoubleSpinBox(); self.sp_zn.setRange(0.0, 20.0); self.sp_zn.setDecimals(2); self.sp_zn.setValue(0.65); self.sp_zn.setSuffix(" ppm")
        self.sp_b = QDoubleSpinBox(); self.sp_b.setRange(0.0, 10.0); self.sp_b.setDecimals(2); self.sp_b.setValue(0.50); self.sp_b.setSuffix(" ppm")
        self.sp_fe = QDoubleSpinBox(); self.sp_fe.setRange(0.0, 50.0); self.sp_fe.setDecimals(2); self.sp_fe.setValue(5.50); self.sp_fe.setSuffix(" ppm")

        self.dt_test = QDateEdit(QDate.currentDate())
        self.dt_test.setCalendarPopup(True)
        self.ed_lab = QLineEdit("District Soil Testing Lab")

        attach_row = QHBoxLayout()
        self.lbl_attach = QLabel("No reference report attached")
        self.lbl_attach.setStyleSheet("color: #64748B; font-size: 11.5px;")
        btn_browse = QPushButton("Attach Report (Image/PDF)")
        btn_browse.setObjectName("SecondaryBtn")
        btn_browse.clicked.connect(self._browse_report)
        btn_ocr = QPushButton("Extract Draft (Optional)")
        btn_ocr.setObjectName("SecondaryBtn")
        btn_ocr.clicked.connect(self._extract_draft_ocr)
        attach_row.addWidget(self.lbl_attach, 1)
        attach_row.addWidget(btn_browse)
        attach_row.addWidget(btn_ocr)

        form.addRow("Land Parcel*:", self.cmb_land)
        form.addRow("Soil pH (1:2.5):", self.sp_ph)
        form.addRow("EC (1:2):", self.sp_ec)
        form.addRow("Nitrogen (N):", self.sp_n)
        form.addRow("Phosphorus (P):", self.sp_p)
        form.addRow("Potassium (K):", self.sp_k)
        form.addRow("Organic Carbon (OC):", self.sp_oc)
        form.addRow("Soil Texture:", self.cmb_texture)
        form.addRow("Soil Depth:", self.sp_depth)
        form.addRow("Drainage:", self.cmb_drainage)
        form.addRow("Sulphur (S):", self.sp_s)
        form.addRow("Zinc (Zn):", self.sp_zn)
        form.addRow("Boron (B):", self.sp_b)
        form.addRow("Iron (Fe):", self.sp_fe)
        form.addRow("Test Date:", self.dt_test)
        form.addRow("Laboratory Name:", self.ed_lab)
        form.addRow("Reference File:", attach_row)
        f_lay.addLayout(form)

        reference_title = QLabel("Public SoilGrids Map Reference (not a laboratory result)")
        reference_title.setObjectName("CardTitle")
        reference_row = QHBoxLayout()
        self.sp_latitude = QDoubleSpinBox()
        self.sp_latitude.setRange(-90, 90)
        self.sp_latitude.setDecimals(5)
        self.sp_latitude.setPrefix("Lat ")
        self.sp_longitude = QDoubleSpinBox()
        self.sp_longitude.setRange(-180, 180)
        self.sp_longitude.setDecimals(5)
        self.sp_longitude.setPrefix("Lon ")
        self.btn_soilgrids = QPushButton("Lookup SoilGrids (no key)")
        self.btn_soilgrids.setObjectName("SecondaryBtn")
        self.btn_soilgrids.clicked.connect(self._fetch_soilgrids)
        reference_row.addWidget(self.sp_latitude)
        reference_row.addWidget(self.sp_longitude)
        reference_row.addWidget(self.btn_soilgrids)
        self.lbl_soilgrids = QLabel(
            "Enter field coordinates. Map estimates do not replace lab analysis."
        )
        self.lbl_soilgrids.setWordWrap(True)
        self.lbl_soilgrids.setStyleSheet("color: #64748B; font-size: 11px;")
        f_lay.addWidget(reference_title)
        f_lay.addLayout(reference_row)
        f_lay.addWidget(self.lbl_soilgrids)

        btn_row = QHBoxLayout()
        btn_save = QPushButton("Save Soil Test")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self._save_test)
        btn_next = QPushButton("Next: Soil Health Analysis →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(4))
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        mid_row.addWidget(form_card, 1)

        # Right Gauges + Bar Chart
        viz_col = QVBoxLayout()
        gauge_card = CardFrame("AgriCard")
        g_lay = QVBoxLayout(gauge_card)
        g_lay.setContentsMargins(14, 12, 14, 12)
        g_top = QHBoxLayout()
        g_title = QLabel("Nutrient Gauges & Status Indicators")
        g_title.setObjectName("CardTitle")
        self.lbl_overall_badge = make_badge("PENDING", "Blue")
        g_top.addWidget(g_title)
        g_top.addStretch()
        g_top.addWidget(self.lbl_overall_badge)
        g_lay.addLayout(g_top)

        self.gauges_container = QVBoxLayout()
        g_lay.addLayout(self.gauges_container)
        viz_col.addWidget(gauge_card)

        chart_card = CardFrame("AgriCard")
        c_lay = QVBoxLayout(chart_card)
        c_lay.setContentsMargins(12, 10, 12, 10)
        c_title = QLabel("Soil NPK vs ICAR Medium Benchmark")
        c_title.setObjectName("CardTitle")
        self.chart = MplCanvas(width=5.2, height=2.6, dpi=100)
        c_lay.addWidget(c_title)
        c_lay.addWidget(self.chart)
        viz_col.addWidget(chart_card)

        mid_row.addLayout(viz_col, 1)
        lay.addLayout(mid_row)

        # Stored Tests Table
        tbl_card = CardFrame("AgriCard")
        t_lay = QVBoxLayout(tbl_card)
        t_lay.setContentsMargins(14, 12, 14, 12)
        t_title = QLabel("Recorded Soil Tests (Click row to activate)")
        t_title.setObjectName("CardTitle")
        self.tbl_tests = QTableWidget(0, 9)
        self.tbl_tests.setHorizontalHeaderLabels([
            "Test ID", "Land ID", "Date", "pH", "EC", "N", "P", "K", "OC (%)"
        ])
        self.tbl_tests.horizontalHeader().setStretchLastSection(True)
        self.tbl_tests.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_tests.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_tests.cellClicked.connect(self._on_table_click)
        self.tbl_tests.setMinimumHeight(170)
        t_lay.addWidget(t_title)
        t_lay.addWidget(self.tbl_tests)
        lay.addWidget(tbl_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _fetch_soilgrids(self) -> None:
        latitude = self.sp_latitude.value()
        longitude = self.sp_longitude.value()
        if latitude == 0 and longitude == 0:
            QMessageBox.warning(self, "Coordinates required", "Enter the field's GPS latitude and longitude.")
            return
        self.btn_soilgrids.setEnabled(False)
        try:
            result = fetch_soilgrids_reference(latitude, longitude)
            if not any(value is not None for value in result["values"].values()):
                self.lbl_soilgrids.setText(
                    f"{result['source']} has no mapped estimates at these coordinates. "
                    "This does not affect laboratory test records."
                )
                return
            labels = {
                "phh2o": "pH (water)",
                "soc": "Organic carbon (g/kg)",
                "nitrogen": "Nitrogen (g/kg)",
                "clay": "Clay (g/kg)",
                "sand": "Sand (g/kg)",
                "silt": "Silt (g/kg)",
                "cec": "CEC (cmol(c)/kg)",
            }
            values = [
                f"{labels[key]}: {value if value is not None else 'unavailable'}"
                for key, value in result["values"].items()
            ]
            self.lbl_soilgrids.setText(
                f"{result['source']} {result['depth']} estimates — " + " | ".join(values)
            )
        except Exception as exc:
            QMessageBox.warning(self, "SoilGrids unavailable", str(exc))
        finally:
            self.btn_soilgrids.setEnabled(True)

    def _browse_report(self) -> None:
        fname, _ = QFileDialog.getOpenFileName(
            self,
            "Select Soil Test Report Reference (Manual / Optional Draft Extract)",
            "",
            "Images or PDF (*.png *.jpg *.jpeg *.pdf *.txt)",
        )
        if fname:
            self._attachment_path = fname
            self.lbl_attach.setText(f"Attached (manual ref): {Path(fname).name}")

    def _extract_draft_ocr(self) -> None:
        if not self._attachment_path:
            QMessageBox.information(self, "Attach Report First", "Attach a soil report PDF, image, or text file first.")
            return
        res = extract_soil_report_draft(self._attachment_path)
        if not res["ok"]:
            QMessageBox.information(self, "Draft Extraction Unavailable", res["message"])
            return
        vals = res["values"]
        preview = "\n".join(f"• {k}: {v}" for k, v in vals.items())
        reply = QMessageBox.question(
            self,
            "Confirm Unverified Draft Values",
            f"{res['message']}\n\n{preview}\n\nLoad these draft values into the form for manual review?",
        )
        if reply != QMessageBox.Yes:
            return
        widget_map = {
            "ph": self.sp_ph,
            "ec": self.sp_ec,
            "nitrogen": self.sp_n,
            "phosphorus": self.sp_p,
            "potassium": self.sp_k,
            "organic_carbon": self.sp_oc,
            "sulphur": self.sp_s,
            "zinc": self.sp_zn,
            "boron": self.sp_b,
            "iron": self.sp_fe,
        }
        for key, value in vals.items():
            if key in widget_map:
                widget_map[key].setValue(float(value))

    def _save_test(self) -> None:
        land_id = self.cmb_land.currentData()
        if not land_id:
            QMessageBox.warning(self, "No Land Selected", "Register a land parcel in Module 2 first.")
            return
        land = self.ctx.db.get_land(land_id)
        if not land:
            return
        payload = {
            "land_id": land_id,
            "farmer_id": land["farmer_id"],
            "ph": self.sp_ph.value(),
            "ec": self.sp_ec.value(),
            "nitrogen": self.sp_n.value(),
            "phosphorus": self.sp_p.value(),
            "potassium": self.sp_k.value(),
            "organic_carbon": self.sp_oc.value(),
            "soil_texture": self.cmb_texture.currentText(),
            "soil_depth_cm": self.sp_depth.value(),
            "drainage": self.cmb_drainage.currentText(),
            "sulphur": self.sp_s.value(),
            "zinc": self.sp_zn.value(),
            "boron": self.sp_b.value(),
            "iron": self.sp_fe.value(),
            "test_date": self.dt_test.date().toString("yyyy-MM-dd"),
            "lab_name": self.ed_lab.text().strip() or "District Soil Lab",
            "report_attachment_path": self._attachment_path,
            "is_demo": 0,
        }
        try:
            tid = self.ctx.db.add_soil_test(payload)
            self.ctx.set_soil_test(tid)
            QMessageBox.information(self, "Saved", f"Soil Test #{tid} recorded for {land_id}.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_table_click(self, row: int, _col: int) -> None:
        item = self.tbl_tests.item(row, 0)
        if item:
            self.ctx.set_soil_test(int(item.text()))

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🧪 {self.ctx.translator.tr('nav_soil_test')}")

    def refresh(self) -> None:
        self.cmb_land.blockSignals(True)
        self.cmb_land.clear()
        for l in self.ctx.db.get_lands():
            self.cmb_land.addItem(f"{l['land_id']} ({l['farmer_name']})", l["land_id"])
        if self.ctx.active_land_id:
            idx = self.cmb_land.findData(self.ctx.active_land_id)
            if idx >= 0:
                self.cmb_land.setCurrentIndex(idx)
        self.cmb_land.blockSignals(False)

        tests = self.ctx.db.get_soil_tests()
        self.tbl_tests.setRowCount(len(tests))
        for i, t in enumerate(tests):
            self.tbl_tests.setItem(i, 0, QTableWidgetItem(str(t["test_id"])))
            self.tbl_tests.setItem(i, 1, QTableWidgetItem(t["land_id"]))
            self.tbl_tests.setItem(i, 2, QTableWidgetItem(t["test_date"]))
            self.tbl_tests.setItem(i, 3, QTableWidgetItem(f"{t['ph']:.2f}"))
            self.tbl_tests.setItem(i, 4, QTableWidgetItem(f"{t['ec']:.2f}"))
            self.tbl_tests.setItem(i, 5, QTableWidgetItem(f"{t['nitrogen']:.0f}"))
            self.tbl_tests.setItem(i, 6, QTableWidgetItem(f"{t['phosphorus']:.0f}"))
            self.tbl_tests.setItem(i, 7, QTableWidgetItem(f"{t['potassium']:.0f}"))
            self.tbl_tests.setItem(i, 8, QTableWidgetItem(f"{t['organic_carbon']:.2f}"))
        self.tbl_tests.resizeColumnsToContents()

        active_test = self.ctx.db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None
        while self.gauges_container.count():
            item = self.gauges_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if active_test:
            analysis = analyze_soil_health(active_test)
            status_map = {f["parameter"]: f["status_color"] for f in analysis["findings"]}
            self.lbl_overall_badge.setText(f"STATUS: {analysis['overall_status'].upper()}")
            self.lbl_overall_badge.deleteLater()
            # Recreate badge in place cleanly:
            self.lbl_overall_badge = make_badge(f"STATUS: {analysis['overall_status'].upper()}", analysis["overall_status"])
            self.gauges_container.addWidget(self.lbl_overall_badge)

            self.gauges_container.addWidget(NutrientGaugeWidget("Soil pH", active_test["ph"], 4.0, 9.5, "", status_map.get("Soil pH (Reaction)", "Green")))
            self.gauges_container.addWidget(NutrientGaugeWidget("Salinity (EC)", active_test["ec"], 0.0, 6.0, "dS/m", status_map.get("EC (Salinity)", "Green")))
            self.gauges_container.addWidget(NutrientGaugeWidget("Nitrogen (N)", active_test["nitrogen"], 0.0, 600.0, "kg/ha", status_map.get("Available Nitrogen (N)", "Green")))
            self.gauges_container.addWidget(NutrientGaugeWidget("Phosphorus (P)", active_test["phosphorus"], 0.0, 50.0, "kg/ha", status_map.get("Available Phosphorus (P)", "Green")))
            self.gauges_container.addWidget(NutrientGaugeWidget("Potassium (K)", active_test["potassium"], 0.0, 400.0, "kg/ha", status_map.get("Available Potassium (K)", "Green")))
            self.gauges_container.addWidget(NutrientGaugeWidget("Organic Carbon", active_test["organic_carbon"], 0.0, 1.2, "%", status_map.get("Organic Carbon", "Green")))

            ax = self.chart.ax
            ax.clear()
            labels = ["N", "P", "K"]
            measured = [active_test["nitrogen"], active_test["phosphorus"], active_test["potassium"]]
            benchmark = [280, 18, 180]
            x = [0, 1, 2]
            ax.bar([i - 0.18 for i in x], measured, width=0.35, label="Measured (kg/ha)", color="#2E7D32")
            ax.bar([i + 0.18 for i in x], benchmark, width=0.35, label="ICAR Medium Ref", color="#90CAF9")
            ax.set_xticks(x)
            ax.set_xticklabels(labels)
            ax.legend(fontsize=8)
            ax.grid(axis="y", linestyle="--", alpha=0.3)
            self.chart.fig.tight_layout()
            self.chart.draw()
