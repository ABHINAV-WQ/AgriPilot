"""Module 11: Complete 11-Stage Visual Cultivation Guidance & Progress Timeline."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from ui.widgets import CardFrame, load_pixmap


class CultivationPage(QWidget):
    """Module 11: Visual 11-stage cultivation timeline with progress tracking."""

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

        self.lbl_heading = QLabel("🌾 Module 11: Complete 11-Stage Cultivation Guidance")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # Header Controls + Crop Image + Overall Progress Bar
        hdr = CardFrame("CreamCard")
        h_lay = QHBoxLayout(hdr)
        h_lay.setContentsMargins(14, 12, 14, 12)
        self.lbl_crop_img = QLabel()
        h_lay.addWidget(self.lbl_crop_img)

        col = QVBoxLayout()
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Selected Crop:</b>"))
        self.cmb_crop = QComboBox()
        self.cmb_crop.currentIndexChanged.connect(self._on_crop_changed)
        top.addWidget(self.cmb_crop, 1)

        btn_next = QPushButton("Next: PDF Reports & History →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(12))
        top.addWidget(btn_next)
        col.addLayout(top)

        self.pb_progress = QProgressBar()
        self.pb_progress.setRange(0, 11)
        self.pb_progress.setValue(0)
        self.pb_progress.setFormat("Cultivation Stages Completed: %v / 11 (%p%)")
        col.addWidget(self.pb_progress)
        h_lay.addLayout(col, 1)
        lay.addWidget(hdr)

        self.stages_layout = QVBoxLayout()
        self.stages_layout.setSpacing(10)
        lay.addLayout(self.stages_layout)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _on_crop_changed(self) -> None:
        ck = self.cmb_crop.currentData()
        if ck and ck != self.ctx.selected_crop_key:
            self.ctx.set_selected_crop(ck)
        else:
            self._render_stages()

    def _toggle_stage(self, crop_key: str, stage_num: int, checked: bool) -> None:
        fid = self.ctx.active_farmer_id or "DEFAULT"
        lid = self.ctx.active_land_id or "DEFAULT"
        self.ctx.db.set_cultivation_stage_done(fid, lid, crop_key, stage_num, checked)
        self._render_stages()

    def _render_stages(self) -> None:
        while self.stages_layout.count():
            it = self.stages_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        crop_key = self.cmb_crop.currentData() or "rice"
        crop = self.ctx.db.get_crop_by_key(crop_key)
        if crop:
            self.lbl_crop_img.setPixmap(load_pixmap(crop["image_path"], 130, 86))

        stages = self.ctx.db.get_cultivation_guide(crop_key)
        fid = self.ctx.active_farmer_id or "DEFAULT"
        lid = self.ctx.active_land_id or "DEFAULT"
        progress = self.ctx.db.get_cultivation_progress(fid, lid, crop_key)
        done_count = sum(1 for s in stages if progress.get(s["stage_number"], False))
        self.pb_progress.setValue(done_count)

        is_te = self.ctx.translator.language == "te"
        for s in stages:
            snum = s["stage_number"]
            done = progress.get(snum, False)
            card = CardFrame("AgriCard")
            if done:
                card.setStyleSheet("QFrame#AgriCard { background-color: #F1F8E9; border: 2px solid #43A047; border-radius: 12px; }")
            c_lay = QHBoxLayout(card)
            c_lay.setContentsMargins(14, 10, 14, 10)
            c_lay.setSpacing(12)

            icon = QLabel()
            icon.setPixmap(load_pixmap(s["image_path"], 52, 52))
            c_lay.addWidget(icon)

            body = QVBoxLayout()
            title = s["stage_name_te"] if is_te else s["stage_name_en"]
            act = s["activity_te"] if is_te else s["activity_en"]
            tim = s["timing_te"] if is_te else s["timing_en"]
            pre = s["precautions_te"] if is_te else s["precautions_en"]
            ins = s["crop_instructions_te"] if is_te else s["crop_instructions_en"]

            lbl_t = QLabel(f"<b>{title}</b> &nbsp; <span style='color:#0277BD;'>[{tim}]</span>")
            lbl_d = QLabel(
                f"<b>Activity:</b> {act}<br>"
                f"<b>Crop Guidance:</b> {ins}<br>"
                f"<b>Precautions:</b> <span style='color:#B71C1C;'>{pre}</span>"
            )
            lbl_d.setWordWrap(True)
            lbl_d.setStyleSheet("font-size: 12.2px; color: #334155;")
            body.addWidget(lbl_t)
            body.addWidget(lbl_d)
            c_lay.addLayout(body, 1)

            chk = QCheckBox("Completed")
            chk.setChecked(done)
            chk.toggled.connect(lambda state, ck=crop_key, sn=snum: self._toggle_stage(ck, sn, state))
            c_lay.addWidget(chk)
            self.stages_layout.addWidget(card)

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🌾 {self.ctx.translator.tr('nav_cultivation')}")
        self._render_stages()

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
        self._render_stages()
