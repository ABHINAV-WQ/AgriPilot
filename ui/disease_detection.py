"""Module 10: CNN / OpenCV Plant Leaf Disease Detection & Screening."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ml.cnn_disease_model import PlantDiseaseCNN
from services.app_paths import user_data_dir
from services.i18n import AppContext
from ui.widgets import CardFrame, MplCanvas, load_pixmap, make_badge


BASE_DIR = Path(__file__).resolve().parent.parent


class DiseaseDetectionPage(QWidget):
    """Module 10: Leaf Upload / Camera Capture + MobileNetV2 CNN / OpenCV Screening."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.cnn = PlantDiseaseCNN()
        self._current_image_path: str = str(BASE_DIR / "assets" / "disease_images" / "sample_early_blight_leaf.png")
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

        self.lbl_heading = QLabel("🍃 Module 10: CNN & OpenCV Plant Disease Detection")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        self.lbl_mode_banner = QLabel(
            f"ℹ️ Engine Status: {self.cnn.status_summary()} | "
            "Image classification is a screening aid only; uncertain results require KVK/expert confirmation."
        )
        self.lbl_mode_banner.setObjectName("DemoBanner")
        self.lbl_mode_banner.setWordWrap(True)
        lay.addWidget(self.lbl_mode_banner)

        # Visual Leaf Comparison Guide
        guide_card = CardFrame("CreamCard")
        g_lay = QHBoxLayout(guide_card)
        g_lay.setContentsMargins(14, 10, 14, 10)
        g_img = QLabel()
        g_img.setPixmap(load_pixmap("assets/disease_images/leaf_comparison_guide.png", 440, 145))
        g_lay.addWidget(g_img)
        g_txt = QLabel(
            "<b>Healthy vs. Diseased Leaf Visual Reference</b><br>"
            "Upload a clear close-up leaf photo against a plain background, capture via webcam, "
            "or try one of the bundled sample leaves to test the analyzer."
        )
        g_txt.setWordWrap(True)
        g_lay.addWidget(g_txt, 1)
        lay.addWidget(guide_card)

        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        # Left Upload / Preview Card
        up_card = CardFrame("AgriCard")
        u_lay = QVBoxLayout(up_card)
        u_lay.setContentsMargins(16, 14, 16, 14)
        u_title = QLabel("Leaf Photograph Preview & Controls")
        u_title.setObjectName("CardTitle")
        u_lay.addWidget(u_title)

        crop_row = QHBoxLayout()
        crop_row.addWidget(QLabel("Crop Context:"))
        self.cmb_crop = QComboBox()
        crop_row.addWidget(self.cmb_crop, 1)
        u_lay.addLayout(crop_row)

        self.lbl_preview = QLabel()
        self.lbl_preview.setAlignment(Qt.AlignCenter)
        self.lbl_preview.setMinimumHeight(220)
        self.lbl_preview.setStyleSheet("background-color: #FAFDF9; border: 2px dashed #A5D6A7; border-radius: 10px;")
        self.lbl_preview.setPixmap(load_pixmap(self._current_image_path, 230, 210))
        u_lay.addWidget(self.lbl_preview)

        btn_row1 = QHBoxLayout()
        btn_upload = QPushButton("📁 Upload Leaf Photo")
        btn_upload.setObjectName("SecondaryBtn")
        btn_upload.clicked.connect(self._upload_image)

        btn_cam = QPushButton("📷 Capture Camera")
        btn_cam.setObjectName("SecondaryBtn")
        btn_cam.clicked.connect(self._capture_camera)

        btn_sample = QPushButton("🧪 Cycle Sample Leaf")
        btn_sample.setObjectName("SecondaryBtn")
        btn_sample.clicked.connect(self._cycle_sample)
        btn_row1.addWidget(btn_upload)
        btn_row1.addWidget(btn_cam)
        btn_row1.addWidget(btn_sample)
        u_lay.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        btn_analyze = QPushButton("🔬 Analyze Leaf Image")
        btn_analyze.setObjectName("PrimaryBtn")
        btn_analyze.clicked.connect(self._analyze)
        btn_next = QPushButton("Next: Cultivation Guide →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(11))
        btn_row2.addWidget(btn_analyze)
        btn_row2.addWidget(btn_next)
        u_lay.addLayout(btn_row2)
        mid_row.addWidget(up_card, 1)

        # Right Results + OpenCV Color Chart
        res_card = CardFrame("AgriCard")
        r_lay = QVBoxLayout(res_card)
        r_lay.setContentsMargins(16, 14, 16, 14)
        r_top = QHBoxLayout()
        r_title = QLabel("Detection & Screening Result")
        r_title.setObjectName("CardTitle")
        self.badge_holder = QHBoxLayout()
        self.badge_holder.addWidget(make_badge("AWAITING SCAN", "Blue"))
        r_top.addWidget(r_title)
        r_top.addStretch()
        r_top.addLayout(self.badge_holder)
        r_lay.addLayout(r_top)

        self.pb_conf = QProgressBar()
        self.pb_conf.setRange(0, 100)
        self.pb_conf.setValue(0)
        self.pb_conf.setFormat("Confidence: %p%")
        r_lay.addWidget(self.pb_conf)

        self.lbl_result = QLabel("Click 'Analyze Leaf Image' to inspect crop, disease, symptoms & safe next steps.")
        self.lbl_result.setWordWrap(True)
        self.lbl_result.setStyleSheet("font-size: 12.5px; color: #1E293B;")
        r_lay.addWidget(self.lbl_result)

        self.chart = MplCanvas(width=4.6, height=2.5, dpi=100)
        self.chart.setMinimumHeight(230)
        r_lay.addWidget(self.chart)
        mid_row.addWidget(res_card, 1)
        lay.addLayout(mid_row)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _upload_image(self) -> None:
        fname, _ = QFileDialog.getOpenFileName(
            self, "Select Leaf Photograph", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if fname:
            self._current_image_path = fname
            self.lbl_preview.setPixmap(load_pixmap(fname, 230, 210))

    def _cycle_sample(self) -> None:
        samples = [
            str(BASE_DIR / "assets" / "disease_images" / "sample_healthy_leaf.png"),
            str(BASE_DIR / "assets" / "disease_images" / "sample_early_blight_leaf.png"),
            str(BASE_DIR / "assets" / "disease_images" / "sample_late_blight_leaf.png"),
        ]
        try:
            idx = (samples.index(self._current_image_path) + 1) % len(samples)
        except ValueError:
            idx = 0
        self._current_image_path = samples[idx]
        self.lbl_preview.setPixmap(load_pixmap(self._current_image_path, 230, 210))

    def _capture_camera(self) -> None:
        try:
            import cv2
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                QMessageBox.information(self, "Camera Unavailable", "No active webcam detected. Please upload a leaf photo instead.")
                return
            ok, frame = cap.read()
            cap.release()
            if not ok or frame is None:
                QMessageBox.warning(self, "Capture Failed", "Could not capture frame from camera.")
                return
            out_dir = user_data_dir() / "images"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"cam_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            cv2.imwrite(str(out_path), frame)
            self._current_image_path = str(out_path)
            self.lbl_preview.setPixmap(load_pixmap(str(out_path), 230, 210))
        except Exception as exc:
            QMessageBox.warning(self, "Camera Error", str(exc))

    def _analyze(self) -> None:
        if not self._current_image_path or not Path(self._current_image_path).exists():
            QMessageBox.warning(self, "No Image", "Please upload or select a leaf image first.")
            return

        catalog = {d["class_label"]: d for d in self.ctx.db.get_all_diseases()}
        crop_key = self.cmb_crop.currentData()
        try:
            res = self.cnn.predict_leaf(self._current_image_path, crop_key, catalog)
        except Exception as exc:
            QMessageBox.critical(self, "Analysis Error", str(exc))
            return

        while self.badge_holder.count():
            it = self.badge_holder.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.badge_holder.addWidget(
            make_badge(res["health_status"].upper(), "Green" if res["is_healthy"] else "Red")
        )
        self.pb_conf.setValue(int(round(res["confidence_pct"])))

        top3_html = ""
        top_preds = res.get("top_predictions") or []
        if len(top_preds) > 1:
            items = [
                f"{p['class_label'].replace('___', ': ').replace('_', ' ')} ({p['confidence_pct']:.1f}%)"
                for p in top_preds
            ]
            top3_html = f"<b>Top-3 Matches:</b> " + " &nbsp;|&nbsp; ".join(items) + "<br>"

        self.lbl_result.setText(
            f"<b>Predicted Crop:</b> {res['predicted_crop']} &nbsp;|&nbsp; "
            f"<b>Predicted Condition:</b> {res['predicted_disease']} ({res['disease_name_te']})<br>"
            f"<b>Pathogen:</b> {res['pathogen_type']} &nbsp;|&nbsp; <b>Mode:</b> {res['model_mode']}<br>"
            f"{top3_html}<br>"
            f"<b>Symptoms:</b> {res['symptoms_en']}<br>"
            f"<b>Recommended Next Steps:</b> {res['next_steps_en']}<br>"
            f"<b>Prevention:</b> {res['prevention_en']}<br>"
            f"<b>Source:</b> {res['reference_source']}<br>"
            f"<i style='color:#B71C1C;'>{res['screening_note']}</i>"
        )

        # OpenCV tissue color breakdown chart
        m = res["opencv_metrics"]
        ax = self.chart.ax
        ax.clear()
        cats = ["Healthy Green", "Yellow Chlorosis", "Brown Necrosis", "Dark Blight"]
        vals = [m["green_ratio"] * 100, m["yellow_ratio"] * 100, m["brown_ratio"] * 100, m["dark_ratio"] * 100]
        ax.bar(cats, vals, color=["#2E7D32", "#FBC02D", "#8D6E63", "#424242"])
        ax.set_ylabel("Leaf Pixel Share (%)", fontsize=8)
        ax.set_title("OpenCV Leaf Tissue Color Analysis", fontsize=9, fontweight="bold")
        ax.tick_params(labelsize=7.5)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

        pid = self.ctx.db.save_disease_image_prediction({
            "farmer_id": self.ctx.active_farmer_id,
            "land_id": self.ctx.active_land_id,
            "image_path": res["image_path"],
            "predicted_crop": res["predicted_crop"],
            "predicted_disease": res["predicted_disease"],
            "class_label": res["class_label"],
            "confidence_pct": res["confidence_pct"],
            "health_status": res["health_status"],
            "model_mode": res["model_mode"],
            "screening_note": res["screening_note"],
            "is_demo": 0,
        })
        self.ctx.last_disease_image_id = pid
        self.ctx.notify_update()

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🍃 {self.ctx.translator.tr('nav_disease_cnn')}")

    def refresh(self) -> None:
        self.cmb_crop.blockSignals(True)
        prev = self.ctx.selected_crop_key or self.cmb_crop.currentData()
        self.cmb_crop.clear()
        for c in self.ctx.db.get_crops():
            self.cmb_crop.addItem(c["name_en"], c["crop_key"])
        if prev:
            idx = self.cmb_crop.findData(prev)
            if idx >= 0:
                self.cmb_crop.setCurrentIndex(idx)
        self.cmb_crop.blockSignals(False)
