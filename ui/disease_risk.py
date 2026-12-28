"""Module 9: ML-Based Weather Disease Risk Prediction."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ml.disease_risk_model import DiseaseRiskPredictor
from services.i18n import AppContext
from ui.widgets import CardFrame, MplCanvas, make_badge


class DiseaseRiskPage(QWidget):
    """Module 9: Weather-driven ML Disease Risk Prediction."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.predictor = DiseaseRiskPredictor()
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

        self.lbl_heading = QLabel("⚠️ Module 9: Weather-Based Disease Risk Prediction (ML)")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        disc = QLabel(
            "ℹ️ Screening Disclaimer: Weather-based disease risk prediction estimates favorable environmental conditions "
            "(trained on synthetic demonstration risk data unless retrained). It is NOT a confirmed disease diagnosis."
        )
        disc.setObjectName("DemoBanner")
        disc.setWordWrap(True)
        lay.addWidget(disc)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Left Inputs
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Risk Assessment Inputs (Auto-synced)")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(8)
        self.cmb_crop = QComboBox()
        self.sp_temp = QDoubleSpinBox(); self.sp_temp.setRange(-5, 50); self.sp_temp.setValue(27.0); self.sp_temp.setSuffix(" °C")
        self.sp_rh = QDoubleSpinBox(); self.sp_rh.setRange(5, 100); self.sp_rh.setValue(84.0); self.sp_rh.setSuffix(" %")
        self.sp_rain = QDoubleSpinBox(); self.sp_rain.setRange(0, 400); self.sp_rain.setValue(24.0); self.sp_rain.setSuffix(" mm")
        self.cmb_stage = QComboBox()
        self.cmb_stage.addItems(["Seedling", "Vegetative", "Flowering", "Grain/Pod Filling", "Maturity"])
        self.chk_prev = QCheckBox("Previous disease occurrence in field/neighboring plots")
        self.lbl_w_src = QLabel("Manual / Weather Record")

        form.addRow("Selected Crop:", self.cmb_crop)
        form.addRow("Temperature:", self.sp_temp)
        form.addRow("Relative Humidity:", self.sp_rh)
        form.addRow("Rainfall:", self.sp_rain)
        form.addRow("Crop Growth Stage:", self.cmb_stage)
        form.addRow("Disease History:", self.chk_prev)
        form.addRow("Weather Source:", self.lbl_w_src)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_pred = QPushButton("Predict Disease Risk")
        btn_pred.setObjectName("PrimaryBtn")
        btn_pred.clicked.connect(self._predict)
        btn_retrain = QPushButton("Retrain CSV...")
        btn_retrain.setObjectName("SecondaryBtn")
        btn_retrain.clicked.connect(self._retrain_csv)
        btn_next = QPushButton("Next: CNN Leaf Scanner →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(10))
        btn_row.addWidget(btn_pred)
        btn_row.addWidget(btn_retrain)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        top_row.addWidget(form_card, 1)

        # Right Risk Indicator + Probability Chart
        res_card = CardFrame("CreamCard")
        r_lay = QVBoxLayout(res_card)
        r_lay.setContentsMargins(16, 14, 16, 14)
        r_top = QHBoxLayout()
        r_title = QLabel("Predicted Disease Risk Level")
        r_title.setObjectName("CardTitle")
        self.badge_holder = QHBoxLayout()
        self.badge_holder.addWidget(make_badge("READY", "Blue"))
        r_top.addWidget(r_title)
        r_top.addStretch()
        r_top.addLayout(self.badge_holder)
        r_lay.addLayout(r_top)

        self.chart = MplCanvas(width=4.8, height=2.4, dpi=100)
        r_lay.addWidget(self.chart)
        self.lbl_meta = QLabel("Run prediction to inspect contributing weather & crop factors.")
        self.lbl_meta.setWordWrap(True)
        r_lay.addWidget(self.lbl_meta)
        top_row.addWidget(res_card, 1)
        lay.addLayout(top_row)

        # Bottom Detailed Cards
        bot_row = QHBoxLayout()
        bot_row.setSpacing(14)

        fac_card = CardFrame("WarningBannerOrange")
        fl_lay = QVBoxLayout(fac_card)
        fl_lay.setContentsMargins(14, 12, 14, 12)
        fl_lay.addWidget(QLabel("<b>🔍 Contributing Factors & Possible Associated Diseases</b>"))
        self.lbl_factors_diseases = QLabel("-")
        self.lbl_factors_diseases.setWordWrap(True)
        fl_lay.addWidget(self.lbl_factors_diseases)
        bot_row.addWidget(fac_card, 1)

        prev_card = CardFrame("InfoBannerBlue")
        pl_lay = QVBoxLayout(prev_card)
        pl_lay.setContentsMargins(14, 12, 14, 12)
        pl_lay.addWidget(QLabel("<b>🛡️ Preventive Field Actions</b>"))
        self.lbl_prevention = QLabel("-")
        self.lbl_prevention.setWordWrap(True)
        pl_lay.addWidget(self.lbl_prevention)
        bot_row.addWidget(prev_card, 1)

        lay.addLayout(bot_row)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _predict(self) -> None:
        crop_key = self.cmb_crop.currentData() or "rice"
        all_dis = [d for d in self.ctx.db.get_all_diseases() if d["crop_key"] == crop_key]
        res = self.predictor.predict_risk(
            crop_key=crop_key,
            temperature=self.sp_temp.value(),
            humidity=self.sp_rh.value(),
            rainfall=self.sp_rain.value(),
            growth_stage=self.cmb_stage.currentText(),
            previous_occurrence=self.chk_prev.isChecked(),
            crop_diseases=all_dis,
            data_source=self.lbl_w_src.text(),
        )

        while self.badge_holder.count():
            it = self.badge_holder.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        col_map = {"Low": "Green", "Medium": "Orange", "High": "Red"}
        self.badge_holder.addWidget(
            make_badge(f"{res['risk_level'].upper()} RISK ({res['confidence_pct']:.1f}%)", col_map.get(res["risk_level"], "Blue"))
        )

        ax = self.chart.ax
        ax.clear()
        probs = res["probabilities"]
        labels = ["Low", "Medium", "High"]
        vals = [probs.get(k, 0.0) for k in labels]
        bars = ax.bar(labels, vals, color=["#2E7D32", "#EF6C00", "#C62828"])
        ax.set_ylim(0, 110)
        ax.set_ylabel("Model Probability (%)", fontsize=8)
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2, f"{b.get_height():.1f}%", ha="center", fontsize=8.5, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

        wi = res.get("wetness_index") or {}
        wi_html = (
            f"<br><b>Wetness-Stress Cross-Check:</b> {wi['index_band']} ({wi['index_score']}/{wi['index_max']})"
            if wi
            else ""
        )
        self.lbl_meta.setText(f"<b>Source:</b> {res['data_source']}{wi_html}<br><i>{res['model_note']}</i>")
        self.lbl_factors_diseases.setText(
            "<b>Contributing Factors:</b><br>• " + "<br>• ".join(res["contributing_factors"])
            + "<br><br><b>Possible Diseases Under These Conditions:</b><br>• " + "<br>• ".join(res["possible_diseases"])
        )
        self.lbl_prevention.setText("• " + "\n• ".join(res["preventive_actions"]))

        rid = self.ctx.db.save_disease_risk({
            "farmer_id": self.ctx.active_farmer_id,
            "land_id": self.ctx.active_land_id,
            **res,
            "is_demo": 0,
        })
        self.ctx.last_disease_risk_id = rid
        self.ctx.notify_update()

    def _retrain_csv(self) -> None:
        fname, _ = QFileDialog.getOpenFileName(
            self,
            "Select Observed Disease-Risk CSV (KVK / Regional Records)",
            "",
            "CSV Files (*.csv)",
        )
        if not fname:
            return
        try:
            metrics = self.predictor.retrain(fname)
            QMessageBox.information(
                self,
                "Disease Risk Model Trained",
                f"Trained on {metrics['dataset_file']} ({metrics['total_samples']} rows).\n"
                f"Test Acc: {metrics['accuracy']*100:.2f}% | Macro F1: {metrics['f1_macro']*100:.2f}%\n"
                f"Synthetic Demo: {metrics['is_synthetic_demo']}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Training Error", str(exc))

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"⚠️ {self.ctx.translator.tr('nav_disease_risk')}")

    def refresh(self) -> None:
        self.cmb_crop.blockSignals(True)
        prev = self.ctx.selected_crop_key or self.cmb_crop.currentData()
        self.cmb_crop.clear()
        for c in self.ctx.db.get_crops():
            self.cmb_crop.addItem(f"{c['name_en']}", c["crop_key"])
        if prev:
            idx = self.cmb_crop.findData(prev)
            if idx >= 0:
                self.cmb_crop.setCurrentIndex(idx)
        self.cmb_crop.blockSignals(False)

        w = self.ctx.db.get_latest_weather()
        if w:
            self.sp_temp.setValue(float(w["temperature_c"]))
            self.sp_rh.setValue(float(w["humidity_pct"]))
            self.sp_rain.setValue(float(w["rainfall_mm"]))
            self.lbl_w_src.setText(f"{w['data_source_type']} ({w['location_name']})")
