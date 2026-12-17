"""AgriPilot Dashboard Page."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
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
from ui.widgets import CardFrame, MplCanvas, StatCard, WorkflowFlowchartWidget, load_pixmap


class DashboardPage(QWidget):
    """Colorful executive agricultural dashboard with workflow flowchart & live SQLite stats."""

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
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(18, 16, 18, 18)
        lay.setSpacing(14)

        # Welcome Banner + Active Farmer Card
        banner = CardFrame("AgriCard")
        banner.setStyleSheet(
            "QFrame#AgriCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #1B5E20, stop:0.6 #2E7D32, stop:1 #43A047); border-radius: 16px; border: none; }"
        )
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(18, 16, 18, 16)

        logo_lbl = QLabel()
        logo_lbl.setPixmap(load_pixmap("assets/icons/agripilot_logo.png", 68, 68))
        b_lay.addWidget(logo_lbl)

        text_col = QVBoxLayout()
        self.lbl_welcome = QLabel("Welcome to AgriPilot")
        self.lbl_welcome.setStyleSheet("color: #FFFFFF; font-size: 21px; font-weight: 800;")
        self.lbl_sub = QLabel("Connected Precision Agriculture Workflow for Farmers & Students")
        self.lbl_sub.setStyleSheet("color: #E8F5E9; font-size: 12.5px;")
        self.lbl_active_info = QLabel("Active Farmer: Not Selected")
        self.lbl_active_info.setStyleSheet(
            "background-color: rgba(255,255,255,0.16); color: #FFFDE7; "
            "padding: 5px 10px; border-radius: 8px; font-weight: 600;"
        )
        text_col.addWidget(self.lbl_welcome)
        text_col.addWidget(self.lbl_sub)
        text_col.addWidget(self.lbl_active_info)
        b_lay.addLayout(text_col, 1)

        btn_start = QPushButton("Start / Continue Workflow →")
        btn_start.setObjectName("AccentBtn")
        btn_start.clicked.connect(lambda: self.ctx.go_to_page(1))
        b_lay.addWidget(btn_start)
        lay.addWidget(banner)

        # Honest Demo Data Banner
        self.lbl_demo_notice = QLabel(self.ctx.translator.tr("dash_demo_notice"))
        self.lbl_demo_notice.setObjectName("DemoBanner")
        self.lbl_demo_notice.setWordWrap(True)
        lay.addWidget(self.lbl_demo_notice)

        # 6 Colorful KPI Cards
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self.card_farmers = StatCard("Registered Farmers", "0", "0 Real | 0 Demo", "#2E7D32", "#FFFFFF", "👨‍🌾")
        self.card_lands = StatCard("Registered Lands", "0", "0 Real | 0 Demo", "#0288D1", "#F4FAFF", "🗺️")
        self.card_soil = StatCard("Soil Tests", "0", "0 Real | 0 Demo", "#689F38", "#F9FBE7", "🧪")
        self.card_crops = StatCard("Crop Recommendations", "0", "ML Predictions", "#EF6C00", "#FFF8F1", "🤖")
        self.card_fert = StatCard("Fertilizer Plans", "0", "Precision NPK", "#8E24AA", "#FAF5FF", "🧺")
        self.card_alerts = StatCard("Disease Alerts", "0", "Risk + Leaf Scans", "#C62828", "#FFF5F5", "⚠️")

        cards = [
            self.card_farmers, self.card_lands, self.card_soil,
            self.card_crops, self.card_fert, self.card_alerts,
        ]
        for i, c in enumerate(cards):
            kpi_grid.addWidget(c, i // 3, i % 3)
        lay.addLayout(kpi_grid)

        # Connected Interactive Flowchart
        self.flowchart = WorkflowFlowchartWidget(self.ctx.go_to_page)
        lay.addWidget(self.flowchart)

        # Middle Row: Weather Summary + Graphical Overview
        mid_row = QHBoxLayout()
        mid_row.setSpacing(12)

        weather_card = CardFrame("AgriCard")
        w_lay = QVBoxLayout(weather_card)
        w_lay.setContentsMargins(14, 12, 14, 12)
        w_title = QLabel("🌤️ Latest Weather Snapshot")
        w_title.setObjectName("CardTitle")
        self.lbl_weather_summary = QLabel("No weather recorded yet.")
        self.lbl_weather_summary.setWordWrap(True)
        self.lbl_weather_summary.setStyleSheet("font-size: 13px; color: #334155;")
        btn_weather = QPushButton("Update Weather (Live / Manual)")
        btn_weather.setObjectName("SecondaryBtn")
        btn_weather.clicked.connect(lambda: self.ctx.go_to_page(8))
        w_lay.addWidget(w_title)
        w_lay.addWidget(self.lbl_weather_summary, 1)
        w_lay.addWidget(btn_weather)
        mid_row.addWidget(weather_card, 1)

        chart_card = CardFrame("AgriCard")
        c_lay = QVBoxLayout(chart_card)
        c_lay.setContentsMargins(12, 10, 12, 10)
        c_title = QLabel("📊 Database Records Breakdown (Real vs Demo)")
        c_title.setObjectName("CardTitle")
        self.chart = MplCanvas(width=5.4, height=2.5, dpi=100)
        c_lay.addWidget(c_title)
        c_lay.addWidget(self.chart)
        mid_row.addWidget(chart_card, 2)
        lay.addLayout(mid_row)

        # Recent Activity Table
        hist_card = CardFrame("AgriCard")
        h_lay = QVBoxLayout(hist_card)
        h_lay.setContentsMargins(14, 12, 14, 12)
        h_title = QLabel("🕒 Recent Workflow Activities")
        h_title.setObjectName("CardTitle")
        self.tbl_history = QTableWidget(0, 5)
        self.tbl_history.setHorizontalHeaderLabels(["Time", "Module", "Action", "Summary", "Record Type"])
        self.tbl_history.horizontalHeader().setStretchLastSection(True)
        self.tbl_history.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_history.setMinimumHeight(180)
        h_lay.addWidget(h_title)
        h_lay.addWidget(self.tbl_history)
        lay.addWidget(hist_card)

        scroll.setWidget(container)
        outer.addWidget(scroll)

    def retranslate(self) -> None:
        tr = self.ctx.translator.tr
        self.lbl_welcome.setText(tr("dash_welcome"))
        self.lbl_sub.setText(tr("dash_subtitle"))
        self.lbl_demo_notice.setText(tr("dash_demo_notice"))
        self.refresh()

    def refresh(self) -> None:
        tr = self.ctx.translator.tr
        counts = self.ctx.db.get_dashboard_counts()

        f = counts["farmers"]
        l = counts["lands"]
        s = counts["soil_tests"]
        r = counts["recommendations"]
        fp = counts["fertilizer_plans"]

        self.card_farmers.update_data(tr("card_farmers"), str(f["total"]), f"{f['real']} Real | {f['demo']} Demo")
        self.card_lands.update_data(tr("card_lands"), str(l["total"]), f"{l['real']} Real | {l['demo']} Demo")
        self.card_soil.update_data(tr("card_soil_tests"), str(s["total"]), f"{s['real']} Real | {s['demo']} Demo")
        self.card_crops.update_data(tr("card_crop_recs"), str(r["total"]), f"{r['real']} Real | {r['demo']} Demo")
        self.card_fert.update_data(tr("card_fert_plans"), str(fp["total"]), f"{fp['real']} Real | {fp['demo']} Demo")
        self.card_alerts.update_data(tr("card_disease_alerts"), str(counts["disease_alerts"]), "Med/High Risk + Suspect Scans")

        # Active context summary
        farmer = self.ctx.db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
        land = self.ctx.db.get_land(self.ctx.active_land_id) if self.ctx.active_land_id else None
        crop = self.ctx.db.get_crop_by_key(self.ctx.selected_crop_key) if self.ctx.selected_crop_key else None
        f_txt = f"{farmer['full_name']} ({farmer['district']})" if farmer else tr("top_none_selected")
        l_txt = f"{land['land_id']} • {land['area_hectares']:.2f} ha" if land else tr("top_none_selected")
        c_txt = crop["name_en"] if crop else tr("top_none_selected")
        self.lbl_active_info.setText(f"👨‍🌾 {f_txt}   |   🗺️ {l_txt}   |   🌱 {c_txt}")

        # Workflow completion markers
        completed = {
            1: farmer is not None,
            2: land is not None,
            3: self.ctx.active_soil_test_id is not None,
            4: self.ctx.active_soil_test_id is not None,
            5: len(self.ctx.last_suitability_results) > 0,
            6: self.ctx.last_crop_rec_id is not None or self.ctx.selected_crop_key is not None,
            7: self.ctx.last_fert_rec_id is not None,
            8: self.ctx.active_weather_id is not None,
            9: self.ctx.last_disease_risk_id is not None,
            10: self.ctx.last_disease_image_id is not None,
            11: self.ctx.selected_crop_key is not None,
            12: farmer is not None,
        }
        self.flowchart.update_states(completed)

        # Weather summary
        w = self.ctx.db.get_latest_weather()
        if w:
            self.lbl_weather_summary.setText(
                f"<b>Location:</b> {w['location_name']}<br>"
                f"<b>Temp:</b> {w['temperature_c']:.1f}°C &nbsp;|&nbsp; "
                f"<b>Humidity:</b> {w['humidity_pct']:.0f}% &nbsp;|&nbsp; "
                f"<b>Rain:</b> {w['rainfall_mm']:.1f} mm<br>"
                f"<b>Source Badge:</b> [{w['data_source_type']}] ({w['provider_name']})"
            )

        # Bar chart (Real vs Demo)
        ax = self.chart.ax
        ax.clear()
        cats = ["Farmers", "Lands", "Soil Tests", "Crop Recs", "Fert Plans"]
        real_vals = [f["real"], l["real"], s["real"], r["real"], fp["real"]]
        demo_vals = [f["demo"], l["demo"], s["demo"], r["demo"], fp["demo"]]
        x = range(len(cats))
        ax.bar(x, real_vals, label="User Real", color="#2E7D32")
        ax.bar(x, demo_vals, bottom=real_vals, label="Demo [DEMO]", color="#FBC02D")
        ax.set_xticks(list(x))
        ax.set_xticklabels(cats, fontsize=8.5)
        ax.set_ylabel("Records", fontsize=8.5)
        ax.legend(fontsize=8)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

        # Recent activities
        hist = self.ctx.db.get_history(limit=12)
        self.tbl_history.setRowCount(len(hist))
        for r_idx, item in enumerate(hist):
            self.tbl_history.setItem(r_idx, 0, QTableWidgetItem(item["created_at"]))
            self.tbl_history.setItem(r_idx, 1, QTableWidgetItem(item["module_name"]))
            self.tbl_history.setItem(r_idx, 2, QTableWidgetItem(item["action_type"]))
            self.tbl_history.setItem(r_idx, 3, QTableWidgetItem(item["summary_text"]))
            self.tbl_history.setItem(r_idx, 4, QTableWidgetItem("DEMO" if item["is_demo"] else "User"))
        self.tbl_history.resizeColumnsToContents()
