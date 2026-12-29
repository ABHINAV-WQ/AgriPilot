"""Module 1: Farmer Registration & Profile Management."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from ui.widgets import CardFrame, make_badge


class FarmerPage(QWidget):
    """Module 1: Farmer Registration with profile cards, CRUD, search, and history."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._editing_id: Optional[str] = None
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

        self.lbl_heading = QLabel("👨‍🌾 Module 1: Farmer Registration & Profile Cards")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Left Form Card
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Register / Edit Farmer Details")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(8)
        self.ed_id = QLineEdit()
        self.ed_id.setPlaceholderText("e.g. FRM-2026-001 (auto-suggested if blank)")
        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("Full Name")
        self.ed_mobile = QLineEdit()
        self.ed_mobile.setPlaceholderText("10-digit mobile number")
        self.ed_village = QLineEdit()
        self.ed_district = QLineEdit()
        self.ed_state = QComboBox()
        self.ed_state.setEditable(True)
        self.ed_state.addItems([
            "Andhra Pradesh", "Telangana", "Karnataka", "Tamil Nadu",
            "Maharashtra", "Punjab", "Madhya Pradesh", "Uttar Pradesh",
        ])
        self.ed_lang = QComboBox()
        self.ed_lang.addItem("English (en)", "en")
        self.ed_lang.addItem("తెలుగు (te)", "te")
        self.sp_exp = QSpinBox()
        self.sp_exp.setRange(0, 80)
        self.sp_exp.setSuffix(" yrs")

        form.addRow("Farmer ID*:", self.ed_id)
        form.addRow("Full Name*:", self.ed_name)
        form.addRow("Mobile Number*:", self.ed_mobile)
        form.addRow("Village*:", self.ed_village)
        form.addRow("District*:", self.ed_district)
        form.addRow("State*:", self.ed_state)
        form.addRow("Preferred Language:", self.ed_lang)
        form.addRow("Farming Experience:", self.sp_exp)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("Add Farmer")
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._save_farmer)

        self.btn_clear = QPushButton("Clear / New")
        self.btn_clear.setObjectName("SecondaryBtn")
        self.btn_clear.clicked.connect(self._clear_form)

        self.btn_next = QPushButton("Next: Land Registration →")
        self.btn_next.setObjectName("AccentBtn")
        self.btn_next.clicked.connect(lambda: self.ctx.go_to_page(2))

        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_clear)
        btn_row.addWidget(self.btn_next)
        f_lay.addLayout(btn_row)
        top_row.addWidget(form_card, 1)

        # Right Active Profile Card + History
        right_col = QVBoxLayout()
        self.profile_card = CardFrame("CreamCard")
        p_lay = QVBoxLayout(self.profile_card)
        p_lay.setContentsMargins(16, 14, 16, 14)
        p_top = QHBoxLayout()
        p_title = QLabel("Selected Farmer Profile Card")
        p_title.setObjectName("CardTitle")
        self.lbl_profile_badge = make_badge("ACTIVE", "Green")
        p_top.addWidget(p_title)
        p_top.addStretch()
        p_top.addWidget(self.lbl_profile_badge)
        p_lay.addLayout(p_top)

        self.lbl_profile_details = QLabel("Select a farmer below to inspect profile and history.")
        self.lbl_profile_details.setWordWrap(True)
        self.lbl_profile_details.setStyleSheet("font-size: 13px; line-height: 1.4;")
        p_lay.addWidget(self.lbl_profile_details)

        p_btns = QHBoxLayout()
        self.btn_edit_sel = QPushButton("Edit Selected")
        self.btn_edit_sel.setObjectName("SecondaryBtn")
        self.btn_edit_sel.clicked.connect(self._load_selected_to_form)
        self.btn_del_sel = QPushButton("Delete Selected")
        self.btn_del_sel.setObjectName("DangerBtn")
        self.btn_del_sel.clicked.connect(self._delete_selected)
        p_btns.addWidget(self.btn_edit_sel)
        p_btns.addWidget(self.btn_del_sel)
        p_lay.addLayout(p_btns)
        right_col.addWidget(self.profile_card)

        hist_card = CardFrame("AgriCard")
        h_lay = QVBoxLayout(hist_card)
        h_lay.setContentsMargins(14, 12, 14, 12)
        h_title = QLabel("Farmer Activity History")
        h_title.setObjectName("CardTitle")
        self.tbl_farmer_hist = QTableWidget(0, 3)
        self.tbl_farmer_hist.setHorizontalHeaderLabels(["Date", "Module", "Summary"])
        self.tbl_farmer_hist.horizontalHeader().setStretchLastSection(True)
        self.tbl_farmer_hist.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_farmer_hist.setMaximumHeight(165)
        h_lay.addWidget(h_title)
        h_lay.addWidget(self.tbl_farmer_hist)
        right_col.addWidget(hist_card)

        top_row.addLayout(right_col, 1)
        lay.addLayout(top_row)

        # Search + Profile Cards Grid
        list_card = CardFrame("AgriCard")
        l_lay = QVBoxLayout(list_card)
        l_lay.setContentsMargins(14, 12, 14, 12)
        search_row = QHBoxLayout()
        l_title = QLabel("Registered Farmers (Click card to activate in workflow)")
        l_title.setObjectName("CardTitle")
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Search by name, ID, mobile, village, district...")
        self.ed_search.textChanged.connect(self._refresh_cards)
        search_row.addWidget(l_title)
        search_row.addStretch()
        search_row.addWidget(self.ed_search, 1)
        l_lay.addLayout(search_row)

        self.cards_grid = QGridLayout()
        self.cards_grid.setSpacing(10)
        l_lay.addLayout(self.cards_grid)
        lay.addWidget(list_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _clear_form(self) -> None:
        self._editing_id = None
        self.ed_id.setReadOnly(False)
        self.ed_id.setText(f"FRM-{datetime.now().strftime('%m%d%H%M')}")
        self.ed_name.clear()
        self.ed_mobile.clear()
        self.ed_village.clear()
        self.ed_district.clear()
        self.sp_exp.setValue(5)
        self.btn_save.setText("Add Farmer")

    def _save_farmer(self) -> None:
        fid = self.ed_id.text().strip() or f"FRM-{datetime.now().strftime('%m%d%H%M%S')}"
        name = self.ed_name.text().strip()
        mobile = self.ed_mobile.text().strip()
        village = self.ed_village.text().strip()
        district = self.ed_district.text().strip()
        state = self.ed_state.currentText().strip()

        if not name or not village or not district or not state:
            QMessageBox.warning(self, "Validation Error", "Full Name, Village, District, and State are required.")
            return
        if not mobile.isdigit() or len(mobile) < 10:
            QMessageBox.warning(self, "Validation Error", "Please enter a valid 10-digit mobile number.")
            return

        payload = {
            "farmer_id": fid,
            "full_name": name,
            "mobile_number": mobile,
            "village": village,
            "district": district,
            "state": state,
            "preferred_language": self.ed_lang.currentData(),
            "experience_years": self.sp_exp.value(),
            "is_demo": 0,
        }
        try:
            if self._editing_id:
                self.ctx.db.update_farmer(self._editing_id, payload)
                QMessageBox.information(self, "Updated", f"Farmer '{name}' updated successfully.")
            else:
                if self.ctx.db.get_farmer(fid):
                    QMessageBox.warning(self, "Duplicate ID", f"Farmer ID '{fid}' already exists.")
                    return
                self.ctx.db.add_farmer(payload)
                QMessageBox.information(self, "Saved", f"Farmer '{name}' registered and set active!")
            self.ctx.set_farmer(fid)
            self._clear_form()
        except Exception as exc:
            QMessageBox.critical(self, "Database Error", str(exc))

    def _load_selected_to_form(self) -> None:
        if not self.ctx.active_farmer_id:
            return
        f = self.ctx.db.get_farmer(self.ctx.active_farmer_id)
        if not f:
            return
        self._editing_id = f["farmer_id"]
        self.ed_id.setText(f["farmer_id"])
        self.ed_id.setReadOnly(True)
        self.ed_name.setText(f["full_name"])
        self.ed_mobile.setText(f["mobile_number"])
        self.ed_village.setText(f["village"])
        self.ed_district.setText(f["district"])
        self.ed_state.setCurrentText(f["state"])
        idx = self.ed_lang.findData(f["preferred_language"])
        if idx >= 0:
            self.ed_lang.setCurrentIndex(idx)
        self.sp_exp.setValue(int(f["experience_years"]))
        self.btn_save.setText("Update Farmer")

    def _delete_selected(self) -> None:
        fid = self.ctx.active_farmer_id
        if not fid:
            return
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete farmer '{fid}' and all associated lands, soil tests, and recommendations?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.ctx.db.delete_farmer(fid)
            farmers = self.ctx.db.get_farmers()
            self.ctx.set_farmer(farmers[0]["farmer_id"] if farmers else None)

    def _refresh_cards(self) -> None:
        while self.cards_grid.count():
            item = self.cards_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        farmers = self.ctx.db.get_farmers(self.ed_search.text())
        for idx, f in enumerate(farmers):
            is_active = f["farmer_id"] == self.ctx.active_farmer_id
            card = CardFrame("AgriCard")
            border_col = "#2E7D32" if is_active else "#CBD5E1"
            bg_col = "#F1F8E9" if is_active else "#FFFFFF"
            card.setStyleSheet(
                f"QFrame#AgriCard {{ background-color: {bg_col}; border: 2px solid {border_col}; border-radius: 12px; }}"
            )
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(12, 10, 12, 10)
            top = QHBoxLayout()
            name_lbl = QLabel(f"<b>{f['full_name']}</b>")
            badge = make_badge("DEMO" if f["is_demo"] else "USER", "Yellow" if f["is_demo"] else "Green")
            top.addWidget(name_lbl)
            top.addStretch()
            top.addWidget(badge)
            c_lay.addLayout(top)

            info = QLabel(
                f"ID: {f['farmer_id']}<br>"
                f"📍 {f['village']}, {f['district']}, {f['state']}<br>"
                f"📱 {f['mobile_number']} | Exp: {f['experience_years']} yrs"
            )
            info.setStyleSheet("font-size: 12px; color: #334155;")
            c_lay.addWidget(info)

            btn_sel = QPushButton("✓ Active Farmer" if is_active else "Select Farmer")
            btn_sel.setObjectName("PrimaryBtn" if is_active else "SecondaryBtn")
            btn_sel.clicked.connect(lambda _=False, fid=f["farmer_id"]: self.ctx.set_farmer(fid))
            c_lay.addWidget(btn_sel)
            self.cards_grid.addWidget(card, idx // 3, idx % 3)

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"👨‍🌾 {self.ctx.translator.tr('nav_farmer')}")

    def refresh(self) -> None:
        self._refresh_cards()
        f = self.ctx.db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
        if f:
            lands = self.ctx.db.get_lands(f["farmer_id"])
            self.lbl_profile_details.setText(
                f"<b>Farmer ID:</b> {f['farmer_id']}<br>"
                f"<b>Name:</b> {f['full_name']}<br>"
                f"<b>Mobile:</b> {f['mobile_number']}<br>"
                f"<b>Location:</b> {f['village']}, {f['district']}, {f['state']}<br>"
                f"<b>Language:</b> {f['preferred_language'].upper()} &nbsp;|&nbsp; "
                f"<b>Experience:</b> {f['experience_years']} years &nbsp;|&nbsp; "
                f"<b>Registered Lands:</b> {len(lands)}"
            )
            self.lbl_profile_badge.setText("DEMO PROFILE" if f["is_demo"] else "ACTIVE USER")
            hist = self.ctx.db.get_history(farmer_id=f["farmer_id"], limit=15)
            self.tbl_farmer_hist.setRowCount(len(hist))
            for i, h in enumerate(hist):
                self.tbl_farmer_hist.setItem(i, 0, QTableWidgetItem(h["created_at"]))
                self.tbl_farmer_hist.setItem(i, 1, QTableWidgetItem(h["module_name"]))
                self.tbl_farmer_hist.setItem(i, 2, QTableWidgetItem(h["summary_text"]))
            self.tbl_farmer_hist.resizeColumnsToContents()
        else:
            self.lbl_profile_details.setText("No farmer selected. Register a new farmer on the left.")
            self.tbl_farmer_hist.setRowCount(0)
