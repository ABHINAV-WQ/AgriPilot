"""Module 12: PDF Report Generation, History Comparison & Database Backup."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from services.report_service import generate_farmer_pdf_report
from services.soil_analyzer import analyze_soil_health, evaluate_land_suitability
from ui.widgets import CardFrame


BASE_DIR = Path(__file__).resolve().parent.parent


class ReportsPage(QWidget):
    """Module 12: Comprehensive PDF Export, Historical Records & SQLite Backup."""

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

        self.lbl_heading = QLabel("📄 Module 12: Reports, History Comparison & SQLite Backup")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Action Card
        act_card = CardFrame("CreamCard")
        a_lay = QHBoxLayout(act_card)
        a_lay.setContentsMargins(16, 14, 16, 14)

        self.lbl_scope = QLabel("Ready to export complete advisory PDF for active farmer & land.")
        self.lbl_scope.setWordWrap(True)
        a_lay.addWidget(self.lbl_scope, 1)

        btn_pdf = QPushButton("📄 Generate & Save PDF Report")
        btn_pdf.setObjectName("PrimaryBtn")
        btn_pdf.clicked.connect(self._export_pdf)

        btn_backup = QPushButton("💾 Backup SQLite Database")
        btn_backup.setObjectName("SecondaryBtn")
        btn_backup.clicked.connect(self._backup_db)

        a_lay.addWidget(btn_pdf)
        a_lay.addWidget(btn_backup)
        lay.addWidget(act_card)

        # Tabbed History & Comparison View
        hist_card = CardFrame("AgriCard")
        h_lay = QVBoxLayout(hist_card)
        h_lay.setContentsMargins(14, 12, 14, 12)
        h_title = QLabel("Saved Decision-Support History & Comparison")
        h_title.setObjectName("CardTitle")
        h_lay.addWidget(h_title)

        self.tabs = QTabWidget()
        self.tbl_recs = QTableWidget(0, 6)
        self.tbl_recs.setHorizontalHeaderLabels(["Date", "Farmer", "Land", "Top 1 Crop", "Top 2", "Selected"])
        self.tbl_recs.horizontalHeader().setStretchLastSection(True)

        self.tbl_fert = QTableWidget(0, 7)
        self.tbl_fert.setHorizontalHeaderLabels(["Date", "Crop", "Area (ha)", "DAP (kg)", "Urea (kg)", "MOP (kg)", "Review Flag"])
        self.tbl_fert.horizontalHeader().setStretchLastSection(True)

        self.tbl_risk = QTableWidget(0, 6)
        self.tbl_risk.setHorizontalHeaderLabels(["Date", "Crop", "Temp/RH/Rain", "Risk Level", "Confidence", "Source"])
        self.tbl_risk.horizontalHeader().setStretchLastSection(True)

        self.tbl_scans = QTableWidget(0, 6)
        self.tbl_scans.setHorizontalHeaderLabels(["Date", "Crop", "Predicted Disease", "Status", "Confidence", "Engine Mode"])
        self.tbl_scans.horizontalHeader().setStretchLastSection(True)

        self.tbl_audit = QTableWidget(0, 5)
        self.tbl_audit.setHorizontalHeaderLabels(["Timestamp", "Farmer", "Module", "Action", "Summary"])
        self.tbl_audit.horizontalHeader().setStretchLastSection(True)

        for t in (self.tbl_recs, self.tbl_fert, self.tbl_risk, self.tbl_scans, self.tbl_audit):
            t.setEditTriggers(QTableWidget.NoEditTriggers)
            t.setMinimumHeight(280)

        self.tabs.addTab(self.tbl_recs, "Crop Recommendations")
        self.tabs.addTab(self.tbl_fert, "Fertilizer Plans")
        self.tabs.addTab(self.tbl_risk, "Disease Risk")
        self.tabs.addTab(self.tbl_scans, "Leaf CNN Scans")
        self.tabs.addTab(self.tbl_audit, "Full Activity Log")
        h_lay.addWidget(self.tabs)
        lay.addWidget(hist_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _export_pdf(self) -> None:
        if not self.ctx.active_farmer_id:
            QMessageBox.warning(self, "No Active Farmer", "Select or register a farmer first.")
            return
        farmer = self.ctx.db.get_farmer(self.ctx.active_farmer_id)
        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        soil_test = self.ctx.db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None

        crop_key = self.ctx.selected_crop_key
        crop_rule = None
        rules = self.ctx.db.get_suitability_rules()
        if crop_key:
            crop_rule = next((r for r in rules if r["crop_key"] == crop_key), None)

        soil_analysis = analyze_soil_health(soil_test, crop_rule=crop_rule) if soil_test else None
        weather = self.ctx.db.get_latest_weather()
        suitability = (
            self.ctx.last_suitability_results
            or (evaluate_land_suitability(land, soil_test, weather, "Kharif", rules) if (land and soil_test) else [])
        )

        recs = self.ctx.db.get_recommendations(farmer["farmer_id"])
        crop_rec = recs[0] if recs else None
        ferts = self.ctx.db.get_fertilizer_recommendations(farmer["farmer_id"])
        fert_rec = ferts[0] if ferts else None
        risks = self.ctx.db.get_disease_risks(farmer["farmer_id"])
        disease_risk = risks[0] if risks else None
        scans = self.ctx.db.get_disease_image_predictions(farmer["farmer_id"])
        disease_scan = scans[0] if scans else None

        guide_crop = crop_key or (crop_rec["selected_crop"] if crop_rec else "rice") or "rice"
        stages = self.ctx.db.get_cultivation_guide(guide_crop)

        default_name = f"AgriPilot_Report_{farmer['farmer_id']}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        out_file, _ = QFileDialog.getSaveFileName(self, "Save AgriPilot PDF Report", default_name, "PDF Files (*.pdf)")
        if not out_file:
            return
        try:
            saved = generate_farmer_pdf_report(
                out_pdf_path=out_file,
                farmer=farmer,
                land=land,
                soil_test=soil_test,
                soil_analysis=soil_analysis,
                suitability_top=suitability,
                crop_rec=crop_rec,
                fert_rec=fert_rec,
                disease_risk=disease_risk,
                disease_scan=disease_scan,
                cultivation_stages=stages,
            )
            self.ctx.db.log_history(farmer["farmer_id"], land["land_id"] if land else None, "PDF Reports", "EXPORT", f"Generated PDF {Path(saved).name}")
            QMessageBox.information(self, "PDF Generated", f"Saved complete AgriPilot advisory report to:\n{saved}")
        except Exception as exc:
            QMessageBox.critical(self, "Report Error", str(exc))

    def _backup_db(self) -> None:
        default_name = f"agripilot_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.db"
        dest, _ = QFileDialog.getSaveFileName(self, "Save SQLite Backup", default_name, "SQLite DB (*.db)")
        if not dest:
            return
        try:
            out = self.ctx.db.backup_database(dest)
            QMessageBox.information(self, "Backup Complete", f"Database backed up safely to:\n{out}")
        except Exception as exc:
            QMessageBox.critical(self, "Backup Error", str(exc))

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"📄 {self.ctx.translator.tr('nav_reports')}")

    def refresh(self) -> None:
        farmer = self.ctx.db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        if farmer:
            self.lbl_scope.setText(
                f"<b>Report Scope:</b> {farmer['full_name']} ({farmer['farmer_id']}) | "
                f"<b>Land:</b> {land['land_id'] if land else 'None'} | "
                f"<b>Crop:</b> {self.ctx.selected_crop_key or 'Auto'}"
            )

        recs = self.ctx.db.get_recommendations()
        self.tbl_recs.setRowCount(len(recs))
        for i, r in enumerate(recs):
            self.tbl_recs.setItem(i, 0, QTableWidgetItem(r["created_at"]))
            self.tbl_recs.setItem(i, 1, QTableWidgetItem(r["farmer_id"]))
            self.tbl_recs.setItem(i, 2, QTableWidgetItem(r["land_id"]))
            self.tbl_recs.setItem(i, 3, QTableWidgetItem(f"{r['top1_crop']} ({r['top1_score']:.1f}%)"))
            self.tbl_recs.setItem(i, 4, QTableWidgetItem(f"{r.get('top2_crop') or '-'} ({r.get('top2_score') or 0:.1f}%)"))
            self.tbl_recs.setItem(i, 5, QTableWidgetItem(r.get("selected_crop") or "-"))

        ferts = self.ctx.db.get_fertilizer_recommendations()
        self.tbl_fert.setRowCount(len(ferts))
        for i, f in enumerate(ferts):
            self.tbl_fert.setItem(i, 0, QTableWidgetItem(f["created_at"]))
            self.tbl_fert.setItem(i, 1, QTableWidgetItem(f["crop_key"]))
            self.tbl_fert.setItem(i, 2, QTableWidgetItem(f"{f['land_area_ha']:.2f}"))
            self.tbl_fert.setItem(i, 3, QTableWidgetItem(f"{f['total_dap_kg']:.1f}"))
            self.tbl_fert.setItem(i, 4, QTableWidgetItem(f"{f['total_urea_kg']:.1f}"))
            self.tbl_fert.setItem(i, 5, QTableWidgetItem(f"{f['total_mop_kg']:.1f}"))
            self.tbl_fert.setItem(i, 6, QTableWidgetItem("REVIEW" if f["needs_review"] else "OK"))

        risks = self.ctx.db.get_disease_risks()
        self.tbl_risk.setRowCount(len(risks))
        for i, r in enumerate(risks):
            self.tbl_risk.setItem(i, 0, QTableWidgetItem(r["created_at"]))
            self.tbl_risk.setItem(i, 1, QTableWidgetItem(r["crop_key"]))
            self.tbl_risk.setItem(i, 2, QTableWidgetItem(f"{r['temperature_c']}°C / {r['humidity_pct']}% / {r['rainfall_mm']}mm"))
            self.tbl_risk.setItem(i, 3, QTableWidgetItem(r["risk_level"]))
            self.tbl_risk.setItem(i, 4, QTableWidgetItem(f"{r['confidence_pct']:.1f}%"))
            self.tbl_risk.setItem(i, 5, QTableWidgetItem(r["data_source"]))

        scans = self.ctx.db.get_disease_image_predictions()
        self.tbl_scans.setRowCount(len(scans))
        for i, s in enumerate(scans):
            self.tbl_scans.setItem(i, 0, QTableWidgetItem(s["created_at"]))
            self.tbl_scans.setItem(i, 1, QTableWidgetItem(s["predicted_crop"]))
            self.tbl_scans.setItem(i, 2, QTableWidgetItem(s["predicted_disease"]))
            self.tbl_scans.setItem(i, 3, QTableWidgetItem(s["health_status"]))
            self.tbl_scans.setItem(i, 4, QTableWidgetItem(f"{s['confidence_pct']:.1f}%"))
            self.tbl_scans.setItem(i, 5, QTableWidgetItem(s["model_mode"]))

        hist = self.ctx.db.get_history(limit=40)
        self.tbl_audit.setRowCount(len(hist))
        for i, h in enumerate(hist):
            self.tbl_audit.setItem(i, 0, QTableWidgetItem(h["created_at"]))
            self.tbl_audit.setItem(i, 1, QTableWidgetItem(h.get("farmer_id") or "-"))
            self.tbl_audit.setItem(i, 2, QTableWidgetItem(h["module_name"]))
            self.tbl_audit.setItem(i, 3, QTableWidgetItem(h["action_type"]))
            self.tbl_audit.setItem(i, 4, QTableWidgetItem(h["summary_text"]))

        for t in (self.tbl_recs, self.tbl_fert, self.tbl_risk, self.tbl_scans, self.tbl_audit):
            t.resizeColumnsToContents()
