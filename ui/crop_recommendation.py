"""Module 6: ML-Based Crop Recommendation (Random Forest) & Model Metrics."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ml.crop_model import CropRecommender
from services.i18n import AppContext
from ui.widgets import CardFrame, load_pixmap, make_badge


class CropRecommendationPage(QWidget):
    """Module 6: ML Crop Recommendation with top-3 ranking, crop cards & confusion matrix."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.recommender = CropRecommender()
        self._last_rec_id: Optional[int] = None
        self._build_ui()
        self.ctx.context_changed.connect(self.refresh)
        self.ctx.translator.language_changed.connect(self.retranslate)
        self.refresh()
        self._refresh_metrics_panel()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 16, 18, 18)
        lay.setSpacing(14)

        self.lbl_heading = QLabel("🤖 Module 6: ML-Based Crop Recommendation (Random Forest)")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        self.lbl_model_banner = QLabel("Loading ML model status...")
        self.lbl_model_banner.setObjectName("DemoBanner")
        self.lbl_model_banner.setWordWrap(True)
        lay.addWidget(self.lbl_model_banner)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        # Left Input Form (Auto-filled from active Soil Test & Weather)
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Model Input Features (Auto-synced from Soil & Weather)")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(7)
        self.ed_n = QLineEdit("90")
        self.ed_p = QLineEdit("45")
        self.ed_k = QLineEdit("45")
        self.ed_ph = QLineEdit("6.5")
        self.ed_temp = QLineEdit("27.0")
        self.ed_rh = QLineEdit("74.0")
        self.ed_rain = QLineEdit("850.0")
        self.cmb_season = QComboBox()
        self.cmb_season.addItems(["Kharif", "Rabi", "Summer", "Annual"])

        form.addRow("Nitrogen (N, kg/ha):", self.ed_n)
        form.addRow("Phosphorus (P, kg/ha):", self.ed_p)
        form.addRow("Potassium (K, kg/ha):", self.ed_k)
        form.addRow("Soil pH:", self.ed_ph)
        form.addRow("Temperature (°C):", self.ed_temp)
        form.addRow("Relative Humidity (%):", self.ed_rh)
        form.addRow("Seasonal Rainfall (mm):", self.ed_rain)
        form.addRow("Target Season:", self.cmb_season)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_sync = QPushButton("Sync from Soil & Weather")
        btn_sync.setObjectName("SecondaryBtn")
        btn_sync.clicked.connect(self._sync_inputs)

        btn_predict = QPushButton("Predict Top 3 Crops")
        btn_predict.setObjectName("PrimaryBtn")
        btn_predict.clicked.connect(self._run_prediction)

        btn_next = QPushButton("Next: Fertilizer Plan →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(7))
        btn_row.addWidget(btn_sync)
        btn_row.addWidget(btn_predict)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        top_row.addWidget(form_card, 1)

        # Right Model Training & Evaluation Card
        eval_card = CardFrame("CreamCard")
        e_lay = QVBoxLayout(eval_card)
        e_lay.setContentsMargins(14, 12, 14, 12)
        e_title = QLabel("Model Evaluation, Confusion Matrix & Retraining")
        e_title.setObjectName("CardTitle")
        self.lbl_metrics = QLabel("-")
        self.lbl_metrics.setWordWrap(True)
        self.lbl_cm_img = QLabel()
        self.lbl_cm_img.setAlignment(Qt.AlignCenter)

        retrain_row = QHBoxLayout()
        btn_retrain_demo = QPushButton("Retrain on Demo CSV")
        btn_retrain_demo.setObjectName("SecondaryBtn")
        btn_retrain_demo.clicked.connect(lambda: self._retrain(None))
        btn_retrain_csv = QPushButton("Train on Custom CSV...")
        btn_retrain_csv.setObjectName("SecondaryBtn")
        btn_retrain_csv.clicked.connect(self._retrain_from_file)
        retrain_row.addWidget(btn_retrain_demo)
        retrain_row.addWidget(btn_retrain_csv)

        e_lay.addWidget(e_title)
        e_lay.addWidget(self.lbl_metrics)
        e_lay.addWidget(self.lbl_cm_img)
        e_lay.addLayout(retrain_row)
        top_row.addWidget(eval_card, 1)
        lay.addLayout(top_row)

        # Top-3 Predictions Cards Container
        res_card = CardFrame("AgriCard")
        r_lay = QVBoxLayout(res_card)
        r_lay.setContentsMargins(14, 12, 14, 12)
        r_title = QLabel("Top 3 ML Crop Recommendations")
        r_title.setObjectName("CardTitle")
        r_lay.addWidget(r_title)

        self.results_row = QHBoxLayout()
        self.results_row.setSpacing(12)
        r_lay.addLayout(self.results_row)

        self.lbl_limitations = QLabel("Click 'Predict Top 3 Crops' to generate ranked suggestions.")
        self.lbl_limitations.setWordWrap(True)
        self.lbl_limitations.setStyleSheet("color: #475569; font-size: 12px; padding-top: 6px;")
        r_lay.addWidget(self.lbl_limitations)
        lay.addWidget(res_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _sync_inputs(self) -> None:
        test = self.ctx.db.get_soil_test(self.ctx.active_soil_test_id) if self.ctx.active_soil_test_id else None
        if test:
            self.ed_n.setText(str(round(float(test["nitrogen"]), 1)))
            self.ed_p.setText(str(round(float(test["phosphorus"]), 1)))
            self.ed_k.setText(str(round(float(test["potassium"]), 1)))
            self.ed_ph.setText(str(round(float(test["ph"]), 2)))
        w = self.ctx.db.get_latest_weather()
        if w:
            self.ed_temp.setText(str(round(float(w["temperature_c"]), 1)))
            self.ed_rh.setText(str(round(float(w["humidity_pct"]), 1)))
            # Weather rainfall is short-term; keep reasonable seasonal baseline if 0
            if float(w["rainfall_mm"]) > 20:
                self.ed_rain.setText(str(round(float(w["rainfall_mm"]) * 12.0, 1)))

    def _run_prediction(self) -> None:
        raw = {
            "N": self.ed_n.text(),
            "P": self.ed_p.text(),
            "K": self.ed_k.text(),
            "ph": self.ed_ph.text(),
            "temperature": self.ed_temp.text(),
            "humidity": self.ed_rh.text(),
            "rainfall": self.ed_rain.text(),
            "season": self.cmb_season.currentText(),
        }
        crops_list = self.ctx.db.get_crops()
        crop_catalog = {c["crop_key"]: c for c in crops_list}

        try:
            pred = self.recommender.predict_top3(raw, crop_catalog)
        except Exception as exc:
            QMessageBox.warning(self, "Input Validation Error", str(exc))
            return

        while self.results_row.count():
            item = self.results_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        suggestions = pred["suggestions"]
        for rank, s in enumerate(suggestions, start=1):
            card = CardFrame("CreamCard" if rank == 1 else "AgriCard")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(12, 10, 12, 10)
            c_lay.setSpacing(6)

            top = QHBoxLayout()
            top.addWidget(make_badge(f"#{rank} MATCH", "Green" if rank == 1 else "Blue"))
            top.addStretch()
            top.addWidget(QLabel(f"<b>{s['score_pct']:.1f}%</b>"))
            c_lay.addLayout(top)

            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            img_lbl.setMinimumHeight(105)
            img_lbl.setPixmap(load_pixmap(s["image_path"] or "assets/crop_images/rice.png", 170, 100))
            c_lay.addWidget(img_lbl)

            c_lay.addWidget(QLabel(f"<b>{s['name_en']}</b> ({s['name_te']})"))
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(round(s["score_pct"])))
            c_lay.addWidget(bar)

            info = QLabel(
                f"<b>Seasons:</b> {s['seasons']}<br>"
                f"<b>Profile:</b> {s['summary']}<br>"
                f"<b>Why:</b> {s['reason']}"
            )
            info.setWordWrap(True)
            info.setMinimumHeight(88)
            info.setStyleSheet("font-size: 11.5px; color: #334155;")
            c_lay.addWidget(info, 1)

            btn_pick = QPushButton(f"Select {s['name_en'].split(' ')[0]} →")
            btn_pick.setObjectName("PrimaryBtn" if rank == 1 else "SecondaryBtn")
            btn_pick.clicked.connect(lambda _=False, ck=s["crop_key"]: self._select_crop(ck))
            c_lay.addWidget(btn_pick)
            self.results_row.addWidget(card, 1)

        self.lbl_limitations.setText(
            "<b>Important Model Explanation & Limitations:</b><br>• "
            + "<br>• ".join(pred["limitations"])
        )

        # Save recommendation to SQLite if farmer & land active
        if self.ctx.active_farmer_id and self.ctx.active_land_id and suggestions:
            rec_id = self.ctx.db.save_crop_recommendation({
                "farmer_id": self.ctx.active_farmer_id,
                "land_id": self.ctx.active_land_id,
                "soil_test_id": self.ctx.active_soil_test_id,
                "top1_crop": suggestions[0]["crop_key"],
                "top1_score": suggestions[0]["score_pct"],
                "top2_crop": suggestions[1]["crop_key"] if len(suggestions) > 1 else None,
                "top2_score": suggestions[1]["score_pct"] if len(suggestions) > 1 else None,
                "top3_crop": suggestions[2]["crop_key"] if len(suggestions) > 2 else None,
                "top3_score": suggestions[2]["score_pct"] if len(suggestions) > 2 else None,
                "selected_crop": suggestions[0]["crop_key"],
                "inputs": pred["inputs"],
                "explanation": suggestions[0]["reason"],
                "model_type": "RandomForest (Synthetic Demo)" if pred["is_synthetic_demo"] else "RandomForest (Custom CSV)",
                "is_demo": 0,
            })
            self._last_rec_id = rec_id
            self.ctx.last_crop_rec_id = rec_id
            if not self.ctx.selected_crop_key:
                self.ctx.set_selected_crop(suggestions[0]["crop_key"])
            else:
                self.ctx.notify_update()

    def _select_crop(self, crop_key: str) -> None:
        if self._last_rec_id:
            self.ctx.db.update_selected_crop_for_rec(self._last_rec_id, crop_key)
        self.ctx.set_selected_crop(crop_key)
        QMessageBox.information(self, "Crop Selected", f"Selected '{crop_key.title()}' for Fertilizer, Risk & Cultivation modules.")

    def _retrain_from_file(self) -> None:
        fname, _ = QFileDialog.getOpenFileName(self, "Select Crop Recommendation CSV", "", "CSV Files (*.csv)")
        if fname:
            self._retrain(fname)

    def _retrain(self, csv_path: Optional[str]) -> None:
        try:
            metrics = self.recommender.retrain(csv_path)
            self._refresh_metrics_panel()
            QMessageBox.information(
                self,
                "Model Trained",
                f"Random Forest retrained on {metrics['dataset_file']}.\n"
                f"Test Accuracy: {metrics['accuracy']*100:.2f}% | F1: {metrics['f1_weighted']*100:.2f}%",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Training Error", str(exc))

    def _refresh_metrics_panel(self) -> None:
        m = self.recommender.get_metrics()
        if not m:
            return
        is_synth = m.get("is_synthetic_demo", True)
        ds_file = m.get("dataset_file", "")
        if is_synth:
            self.lbl_model_banner.setText(
                "⚠️ DEMONSTRATION MODEL NOTICE: Currently loaded Random Forest model was trained on "
                "'crop_recommendation_demo.csv' (SYNTHETIC demonstration data). Do not treat as validated clinical agronomic advice without retraining on a real regional dataset."
            )
        elif "crop_recommendation_real" in ds_file.lower():
            self.lbl_model_banner.setText(
                f"ℹ️ BENCHMARK MODEL ({ds_file}, {m.get('total_samples')} rows): High random-split accuracy on the Kaggle "
                "educational dataset is NOT regional/farm validation. Cross-check with Module 5 Land Suitability and local KVK advice."
            )
        else:
            self.lbl_model_banner.setText(
                f"ℹ️ Trained on supplied dataset: {ds_file} ({m.get('total_samples')} samples). "
                "Verify locally with field trials before advisory use."
            )
        cv = m.get("cross_validation") or {}
        cv_html = (
            f"<br><b>{cv['n_splits']}-Fold CV:</b> {cv['accuracy_mean']*100:.2f}% ± {cv['accuracy_std']*100:.2f}% "
            f"(Macro F1: {cv['f1_macro_mean']*100:.2f}%)"
            if cv
            else ""
        )
        rob = m.get("noise_robustness") or {}
        rob_html = (
            f"<br><b>Noise Robustness (±10% / ±35% std):</b> "
            f"{rob.get('sigma_10pct', 0)*100:.1f}% / {rob.get('sigma_35pct', 0)*100:.1f}%"
            if rob
            else ""
        )
        self.lbl_metrics.setText(
            f"<b>Algorithm:</b> {m.get('algorithm')} &nbsp;|&nbsp; <b>Classes:</b> {m.get('num_classes')}<br>"
            f"<b>Train/Test:</b> {m.get('train_samples')}/{m.get('test_samples')} &nbsp;|&nbsp; "
            f"<b>Accuracy:</b> {m.get('accuracy', 0)*100:.2f}% &nbsp;|&nbsp; "
            f"<b>Precision:</b> {m.get('precision_weighted', 0)*100:.2f}% &nbsp;|&nbsp; "
            f"<b>F1:</b> {m.get('f1_weighted', 0)*100:.2f}%"
            f"{cv_html}{rob_html}"
        )
        cm_path = m.get("confusion_matrix_path", "")
        if cm_path and Path(cm_path).exists():
            self.lbl_cm_img.setPixmap(load_pixmap(cm_path, 420, 260))

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🤖 {self.ctx.translator.tr('nav_crop_rec')}")

    def refresh(self) -> None:
        self._sync_inputs()
