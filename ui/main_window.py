"""Main Desktop Window integrating all 12 AgriPilot modules & Dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from services.i18n import AppContext
from ui.ai_assistant import AiAssistantPage
from services.languages import LANGUAGES
from ui.crop_recommendation import CropRecommendationPage
from ui.crop_suitability import CropSuitabilityPage
from ui.cultivation import CultivationPage
from ui.dashboard import DashboardPage
from ui.disease_detection import DiseaseDetectionPage
from ui.disease_risk import DiseaseRiskPage
from ui.farmer import FarmerPage
from ui.fertilizer import FertilizerPage
from ui.land import LandPage
from ui.reports import ReportsPage
from ui.soil_analysis import SoilAnalysisPage
from ui.soil_testing import SoilTestingPage
from ui.weather import WeatherPage
from ui.widgets import load_pixmap


BASE_DIR = Path(__file__).resolve().parent.parent


class MainWindow(QMainWindow):
    """AgriPilot integrated PySide6 desktop window."""

    NAV_ITEMS: List[Tuple[str, str]] = [
        ("nav_dashboard", "🏠"),
        ("nav_farmer", "👨‍🌾"),
        ("nav_land", "🗺️"),
        ("nav_soil_test", "🧪"),
        ("nav_soil_analysis", "📊"),
        ("nav_suitability", "✅"),
        ("nav_crop_rec", "🤖"),
        ("nav_fertilizer", "🧺"),
        ("nav_weather", "🌤️"),
        ("nav_disease_risk", "⚠️"),
        ("nav_disease_cnn", "🍃"),
        ("nav_cultivation", "🌾"),
        ("nav_reports", "📄"),
        ("nav_ai_assistant", "🤖"),
    ]

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("AgriPilot – Intelligent Farming Assistant")
        self.resize(1340, 840)
        logo_path = BASE_DIR / "assets" / "icons" / "agripilot_logo.png"
        if logo_path.exists():
            self.setWindowIcon(QIcon(str(logo_path)))

        self.nav_buttons: List[QPushButton] = []
        self._build_ui()
        self.ctx.context_changed.connect(self._update_top_bar)
        self.ctx.navigate_requested.connect(self.switch_page)
        self.ctx.translator.language_changed.connect(self.retranslate)

        self.switch_page(0)
        self._update_top_bar()
        self.retranslate()

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("MainContainer")
        root_lay = QHBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Left Navigation Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(258)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(12, 14, 12, 14)
        sb_lay.setSpacing(6)

        brand_row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(load_pixmap("assets/icons/agripilot_logo.png", 40, 40))
        brand_col = QVBoxLayout()
        lbl_brand = QLabel("AgriPilot")
        lbl_brand.setObjectName("SidebarBrand")
        lbl_tag = QLabel("AI Farming Assistant")
        lbl_tag.setObjectName("SidebarTag")
        brand_col.addWidget(lbl_brand)
        brand_col.addWidget(lbl_tag)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_col)
        sb_lay.addLayout(brand_row)

        sb_scroll = QScrollArea()
        sb_scroll.setWidgetResizable(True)
        sb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sb_inner = QWidget()
        sb_inner.setStyleSheet("background-color: transparent;")
        nav_lay = QVBoxLayout(sb_inner)
        nav_lay.setContentsMargins(0, 6, 0, 6)
        nav_lay.setSpacing(4)

        for idx, (key, icon) in enumerate(self.NAV_ITEMS):
            btn = QPushButton(f"{icon}  {self.ctx.translator.tr(key)}")
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=idx: self.switch_page(p))
            self.nav_buttons.append(btn)
            nav_lay.addWidget(btn)
        nav_lay.addStretch()
        sb_scroll.setWidget(sb_inner)
        sb_lay.addWidget(sb_scroll, 1)

        lbl_offline = QLabel("🌐 Internet required at startup")
        lbl_offline.setStyleSheet("color: #C8E6C9; font-size: 11px; padding: 4px;")
        sb_lay.addWidget(lbl_offline)
        root_lay.addWidget(sidebar)

        # Right Area: Top Bar + Stacked Pages
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(60)
        tb_lay = QHBoxLayout(topbar)
        tb_lay.setContentsMargins(18, 8, 18, 8)
        tb_lay.setSpacing(10)

        self.lbl_top_title = QLabel(self.ctx.translator.tr("app_title"))
        self.lbl_top_title.setObjectName("TopTitle")
        tb_lay.addWidget(self.lbl_top_title)
        tb_lay.addStretch()

        self.lbl_context_pill = QLabel("Farmer: -")
        self.lbl_context_pill.setObjectName("ContextPill")
        tb_lay.addWidget(self.lbl_context_pill)

        self.cmb_lang = QComboBox()
        for code, (english_name, native_name) in LANGUAGES.items():
            self.cmb_lang.addItem(f"🌐 {native_name} — {english_name}", code)
        lang_index = self.cmb_lang.findData(self.ctx.translator.language)
        if lang_index >= 0:
            self.cmb_lang.setCurrentIndex(lang_index)
        self.cmb_lang.currentIndexChanged.connect(self._on_lang_change)
        tb_lay.addWidget(self.cmb_lang)

        self.btn_alerts = QPushButton("🔔 Alerts (0)")
        self.btn_alerts.setObjectName("SecondaryBtn")
        self.btn_alerts.clicked.connect(self._show_alerts_popup)
        tb_lay.addWidget(self.btn_alerts)

        self.btn_profile = QPushButton("👤 Farmer Profile")
        self.btn_profile.setObjectName("PrimaryBtn")
        self.btn_profile.clicked.connect(lambda: self.switch_page(1))
        tb_lay.addWidget(self.btn_profile)
        right_col.addWidget(topbar)

        self.stack = QStackedWidget()
        self.pages = [
            DashboardPage(self.ctx),
            FarmerPage(self.ctx),
            LandPage(self.ctx),
            SoilTestingPage(self.ctx),
            SoilAnalysisPage(self.ctx),
            CropSuitabilityPage(self.ctx),
            CropRecommendationPage(self.ctx),
            FertilizerPage(self.ctx),
            WeatherPage(self.ctx),
            DiseaseRiskPage(self.ctx),
            DiseaseDetectionPage(self.ctx),
            CultivationPage(self.ctx),
            ReportsPage(self.ctx),
            AiAssistantPage(self.ctx),
        ]
        for p in self.pages:
            self.stack.addWidget(p)
        right_col.addWidget(self.stack, 1)

        root_lay.addLayout(right_col, 1)
        self.setCentralWidget(central)

    def switch_page(self, index: int) -> None:
        if index < 0 or index >= len(self.pages):
            return
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        page = self.pages[index]
        if hasattr(page, "refresh"):
            page.refresh()

    def _on_lang_change(self) -> None:
        lang = self.cmb_lang.currentData()
        if lang:
            self.ctx.translator.set_language(lang)

    def retranslate(self) -> None:
        tr = self.ctx.translator.tr
        self.lbl_top_title.setText(tr("app_title"))
        for idx, (key, icon) in enumerate(self.NAV_ITEMS):
            self.nav_buttons[idx].setText(f"{icon}  {tr(key)}")
        self._update_top_bar()

    def _update_top_bar(self) -> None:
        farmer = self.ctx.db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        crop = self.ctx.db.get_crop_by_key(self.ctx.selected_crop_key) if self.ctx.selected_crop_key else None
        f_name = farmer["full_name"] if farmer else "None"
        l_id = land["land_id"] if land else "None"
        c_name = crop["name_en"].split(" ")[0] if crop else "None"
        self.lbl_context_pill.setText(f"👨‍🌾 {f_name}  |  🗺️ {l_id}  |  🌱 {c_name}")

        counts = self.ctx.db.get_dashboard_counts()
        fert_reviews = sum(1 for r in self.ctx.db.get_fertilizer_recommendations() if r["needs_review"])
        total_alerts = counts["disease_alerts"] + fert_reviews
        self.btn_alerts.setText(f"🔔 Alerts ({total_alerts})")

    def _show_alerts_popup(self) -> None:
        msgs = []
        for r in self.ctx.db.get_fertilizer_recommendations():
            if r["needs_review"]:
                msgs.append(f"• Fertilizer Review ({r['crop_key']}): {r['warning_message'][:110]}...")
        for dr in self.ctx.db.get_disease_risks():
            if dr["risk_level"] in ("High", "Medium"):
                msgs.append(f"• {dr['risk_level']} Disease Risk ({dr['crop_key']}): {dr['created_at']}")
        for sc in self.ctx.db.get_disease_image_predictions():
            if sc["health_status"] != "Healthy":
                msgs.append(f"• Leaf Scan Alert: {sc['predicted_disease']} ({sc['confidence_pct']:.1f}%)")
        if not msgs:
            msgs = ["No active agronomic alerts. All checked parameters are normal."]
        QMessageBox.information(self, "AgriPilot Active Alerts", "\n".join(msgs[:10]))
