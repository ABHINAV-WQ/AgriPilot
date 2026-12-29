"""Module 2: Land Registration with Soil-Type Illustrations & Table/Detail View."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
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

from services.fertilizer_engine import convert_to_hectares
from services.i18n import AppContext
from ui.widgets import CardFrame, load_pixmap


SOIL_IMAGE_MAP = {
    "Alluvial / Clay Loam": "assets/illustrations/soil_alluvial.png",
    "Black Cotton Soil": "assets/illustrations/soil_black.png",
    "Red Sandy Loam": "assets/illustrations/soil_red.png",
    "Sandy Soil": "assets/illustrations/soil_sandy.png",
    "Laterite / Gravelly": "assets/illustrations/soil_laterite.png",
}


class LandPage(QWidget):
    """Module 2: Land Registration connected to active Farmer."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._editing_land_id: Optional[str] = None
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

        self.lbl_heading = QLabel("🗺️ Module 2: Land Registration & Soil-Type Visuals")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Form Card
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Register / Edit Agricultural Land Parcel")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(8)
        self.ed_land_id = QLineEdit()
        self.ed_land_id.setPlaceholderText("e.g. LND-2026-001")
        self.cmb_farmer = QComboBox()
        self.sp_area = QDoubleSpinBox()
        self.sp_area.setRange(0.05, 5000.0)
        self.sp_area.setDecimals(2)
        self.sp_area.setValue(2.0)
        self.cmb_unit = QComboBox()
        self.cmb_unit.addItems(["acre", "hectare", "gunta", "bigha"])
        self.ed_location = QLineEdit()
        self.ed_location.setPlaceholderText("Village / Survey No / Block")
        self.cmb_soil = QComboBox()
        self.cmb_soil.addItems(list(SOIL_IMAGE_MAP.keys()))
        self.cmb_soil.currentTextChanged.connect(self._update_soil_preview)
        self.chk_irrigated = QCheckBox("Irrigation Available")
        self.chk_irrigated.setChecked(True)
        self.cmb_water = QComboBox()
        self.cmb_water.setEditable(True)
        self.cmb_water.addItems(["Borewell", "Canal", "Drip / Borewell", "Tank / Pond", "Rainfed Only"])
        self.ed_prev_crop = QLineEdit()
        self.ed_prev_crop.setPlaceholderText("e.g. Paddy, Cotton, Pulses")
        self.ed_ownership = QLineEdit("Patta Owned")

        form.addRow("Land ID*:", self.ed_land_id)
        form.addRow("Farmer*:", self.cmb_farmer)
        form.addRow("Land Area*:", self.sp_area)
        form.addRow("Area Unit:", self.cmb_unit)
        form.addRow("Village & Location*:", self.ed_location)
        form.addRow("Soil Type:", self.cmb_soil)
        form.addRow("Irrigation:", self.chk_irrigated)
        form.addRow("Water Source:", self.cmb_water)
        form.addRow("Previous Crop:", self.ed_prev_crop)
        form.addRow("Ownership Info:", self.ed_ownership)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("Save Land")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._save_land)
        btn_clear = QPushButton("Clear / New")
        btn_clear.setObjectName("SecondaryBtn")
        btn_clear.clicked.connect(self._clear_form)
        btn_next = QPushButton("Next: Soil Testing →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(3))
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(btn_clear)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        top_row.addWidget(form_card, 1)

        # Right Visual Soil Card + Land Detail View
        right_col = QVBoxLayout()
        soil_card = CardFrame("CreamCard")
        s_lay = QVBoxLayout(soil_card)
        s_lay.setContentsMargins(16, 14, 16, 14)
        s_title = QLabel("Soil-Type Visual Guide & Active Land Card")
        s_title.setObjectName("CardTitle")
        self.lbl_soil_img = QLabel()
        self.lbl_soil_img.setAlignment(Qt.AlignCenter)
        self.lbl_land_detail = QLabel("Select a land row below to inspect details.")
        self.lbl_land_detail.setWordWrap(True)
        self.lbl_land_detail.setStyleSheet("font-size: 13px; color: #334155;")

        det_btns = QHBoxLayout()
        btn_edit = QPushButton("Edit Selected Land")
        btn_edit.setObjectName("SecondaryBtn")
        btn_edit.clicked.connect(self._load_active_land_to_form)
        btn_del = QPushButton("Delete Land")
        btn_del.setObjectName("DangerBtn")
        btn_del.clicked.connect(self._delete_land)
        det_btns.addWidget(btn_edit)
        det_btns.addWidget(btn_del)

        s_lay.addWidget(s_title)
        s_lay.addWidget(self.lbl_soil_img)
        s_lay.addWidget(self.lbl_land_detail)
        s_lay.addLayout(det_btns)
        right_col.addWidget(soil_card)
        top_row.addLayout(right_col, 1)
        lay.addLayout(top_row)

        # Table of Registered Lands
        tbl_card = CardFrame("AgriCard")
        t_lay = QVBoxLayout(tbl_card)
        t_lay.setContentsMargins(14, 12, 14, 12)
        t_title = QLabel("Registered Land Records (Click row to activate)")
        t_title.setObjectName("CardTitle")
        self.tbl_lands = QTableWidget(0, 8)
        self.tbl_lands.setHorizontalHeaderLabels([
            "Land ID", "Farmer", "Area", "Hectares", "Location", "Soil Type", "Water", "Record Type"
        ])
        self.tbl_lands.horizontalHeader().setStretchLastSection(True)
        self.tbl_lands.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_lands.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_lands.cellClicked.connect(self._on_table_click)
        self.tbl_lands.setMinimumHeight(210)
        t_lay.addWidget(t_title)
        t_lay.addWidget(self.tbl_lands)
        lay.addWidget(tbl_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)
        self._update_soil_preview(self.cmb_soil.currentText())

    def _update_soil_preview(self, soil_type: str) -> None:
        img_path = SOIL_IMAGE_MAP.get(soil_type, "assets/illustrations/soil_alluvial.png")
        self.lbl_soil_img.setPixmap(load_pixmap(img_path, 280, 148))

    def _clear_form(self) -> None:
        self._editing_land_id = None
        self.ed_land_id.setReadOnly(False)
        self.ed_land_id.setText(f"LND-{datetime.now().strftime('%m%d%H%M')}")
        self.ed_location.clear()
        self.ed_prev_crop.clear()
        self.btn_save.setText("Save Land")

    def _save_land(self) -> None:
        farmer_id = self.cmb_farmer.currentData()
        if not farmer_id:
            QMessageBox.warning(self, "No Farmer", "Please register a farmer in Module 1 first.")
            return
        lid = self.ed_land_id.text().strip() or f"LND-{datetime.now().strftime('%m%d%H%M%S')}"
        loc = self.ed_location.text().strip()
        if not loc:
            QMessageBox.warning(self, "Validation Error", "Village & Location is required.")
            return

        area = float(self.sp_area.value())
        unit = self.cmb_unit.currentText()
        area_ha = convert_to_hectares(area, unit)
        payload = {
            "land_id": lid,
            "farmer_id": farmer_id,
            "land_area": area,
            "area_unit": unit,
            "area_hectares": area_ha,
            "village_location": loc,
            "soil_type": self.cmb_soil.currentText(),
            "irrigation_available": 1 if self.chk_irrigated.isChecked() else 0,
            "water_source": self.cmb_water.currentText().strip(),
            "previous_crop": self.ed_prev_crop.text().strip(),
            "ownership_info": self.ed_ownership.text().strip(),
            "is_demo": 0,
        }
        try:
            if self._editing_land_id:
                self.ctx.db.update_land(self._editing_land_id, payload)
                QMessageBox.information(self, "Updated", f"Land '{lid}' updated ({area_ha:.3f} ha).")
            else:
                if self.ctx.db.get_land(lid):
                    QMessageBox.warning(self, "Duplicate ID", f"Land ID '{lid}' already exists.")
                    return
                self.ctx.db.add_land(payload)
                QMessageBox.information(self, "Saved", f"Land '{lid}' registered ({area_ha:.3f} ha) and set active!")
            self.ctx.set_land(lid)
            self._clear_form()
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_table_click(self, row: int, _col: int) -> None:
        item = self.tbl_lands.item(row, 0)
        if item:
            self.ctx.set_land(item.text())

    def _load_active_land_to_form(self) -> None:
        if not self.ctx.active_land_id:
            return
        l = self.ctx.db.get_land(self.ctx.active_land_id)
        if not l:
            return
        self._editing_land_id = l["land_id"]
        self.ed_land_id.setText(l["land_id"])
        self.ed_land_id.setReadOnly(True)
        idx = self.cmb_farmer.findData(l["farmer_id"])
        if idx >= 0:
            self.cmb_farmer.setCurrentIndex(idx)
        self.sp_area.setValue(float(l["land_area"]))
        self.cmb_unit.setCurrentText(l["area_unit"])
        self.ed_location.setText(l["village_location"])
        self.cmb_soil.setCurrentText(l["soil_type"])
        self.chk_irrigated.setChecked(bool(l["irrigation_available"]))
        self.cmb_water.setCurrentText(l["water_source"])
        self.ed_prev_crop.setText(l["previous_crop"])
        self.ed_ownership.setText(l["ownership_info"])
        self.btn_save.setText("Update Land")

    def _delete_land(self) -> None:
        lid = self.ctx.active_land_id
        if not lid:
            return
        if QMessageBox.question(self, "Confirm", f"Delete land '{lid}'?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.ctx.db.delete_land(lid)
            lands = self.ctx.db.get_lands(self.ctx.active_farmer_id)
            self.ctx.set_land(lands[0]["land_id"] if lands else None)

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🗺️ {self.ctx.translator.tr('nav_land')}")

    def refresh(self) -> None:
        self.cmb_farmer.blockSignals(True)
        self.cmb_farmer.clear()
        for f in self.ctx.db.get_farmers():
            self.cmb_farmer.addItem(f"{f['full_name']} ({f['farmer_id']})", f["farmer_id"])
        if self.ctx.active_farmer_id:
            idx = self.cmb_farmer.findData(self.ctx.active_farmer_id)
            if idx >= 0:
                self.cmb_farmer.setCurrentIndex(idx)
        self.cmb_farmer.blockSignals(False)

        lands = self.ctx.db.get_lands()
        self.tbl_lands.setRowCount(len(lands))
        for i, l in enumerate(lands):
            self.tbl_lands.setItem(i, 0, QTableWidgetItem(l["land_id"]))
            self.tbl_lands.setItem(i, 1, QTableWidgetItem(l["farmer_name"]))
            self.tbl_lands.setItem(i, 2, QTableWidgetItem(f"{l['land_area']} {l['area_unit']}"))
            self.tbl_lands.setItem(i, 3, QTableWidgetItem(f"{l['area_hectares']:.3f} ha"))
            self.tbl_lands.setItem(i, 4, QTableWidgetItem(l["village_location"]))
            self.tbl_lands.setItem(i, 5, QTableWidgetItem(l["soil_type"]))
            self.tbl_lands.setItem(i, 6, QTableWidgetItem(f"{'Yes' if l['irrigation_available'] else 'No'} ({l['water_source']})"))
            self.tbl_lands.setItem(i, 7, QTableWidgetItem("DEMO" if l["is_demo"] else "User"))
        self.tbl_lands.resizeColumnsToContents()

        active_land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        if active_land:
            self._update_soil_preview(active_land["soil_type"])
            self.lbl_land_detail.setText(
                f"<b>Active Land:</b> {active_land['land_id']} {'[DEMO]' if active_land['is_demo'] else ''}<br>"
                f"<b>Farmer:</b> {active_land['farmer_name']} ({active_land['farmer_id']})<br>"
                f"<b>Area:</b> {active_land['land_area']} {active_land['area_unit']} ({active_land['area_hectares']:.3f} hectares)<br>"
                f"<b>Soil Type:</b> {active_land['soil_type']} | <b>Water:</b> {active_land['water_source']}<br>"
                f"<b>Previous Crop:</b> {active_land['previous_crop'] or '-'} | <b>Ownership:</b> {active_land['ownership_info']}"
            )
        else:
            self.lbl_land_detail.setText("No land selected.")
