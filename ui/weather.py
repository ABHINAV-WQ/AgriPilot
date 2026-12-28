"""Module 8: Weather Integration (Open-Meteo Live/Forecast + Offline Manual Fallback)."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QCoreApplication, QLocationPermission, QPermission, Qt
from PySide6.QtPositioning import QGeoPositionInfoSource
from PySide6.QtWidgets import (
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

from services.i18n import AppContext
from services.weather_service import (
    fetch_nasa_power_history,
    fetch_open_meteo_weather,
    resolve_coordinates,
)
from ui.widgets import CardFrame, MplCanvas, StatCard, make_badge


class WeatherPage(QWidget):
    """Module 8: Live Open-Meteo API integration with Manual Entry offline support."""

    def __init__(self, ctx: AppContext, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._position_source: Optional[QGeoPositionInfoSource] = None
        self._location_request_pending = False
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

        self.lbl_heading = QLabel("🌤️ Module 8: Weather Integration (Open-Meteo & Manual Fallback)")
        self.lbl_heading.setObjectName("SectionTitle")
        lay.addWidget(self.lbl_heading)

        # KPI Row
        kpi_row = QHBoxLayout()
        self.w_temp = StatCard("Temperature", "-- °C", "Current / Entered", "#EF6C00", "#FFF8F1", "🌡️")
        self.w_rh = StatCard("Humidity", "-- %", "Relative Humidity", "#0288D1", "#F4FAFF", "💧")
        self.w_rain = StatCard("Rainfall", "-- mm", "Precipitation", "#2E7D32", "#F4F9F4", "🌧️")
        self.w_src = StatCard("Data Source", "--", "Live / Forecast / Manual", "#6A1B9A", "#FAF5FF", "📡")
        for c in (self.w_temp, self.w_rh, self.w_rain, self.w_src):
            kpi_row.addWidget(c)
        lay.addLayout(kpi_row)

        mid_row = QHBoxLayout()
        mid_row.setSpacing(14)

        # Left Controls (Live Open-Meteo + Manual Input)
        form_card = CardFrame("AgriCard")
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_title = QLabel("Fetch Live Open-Meteo Weather or Enter Manually")
        f_title.setObjectName("CardTitle")
        f_lay.addWidget(f_title)

        form = QFormLayout()
        form.setSpacing(7)
        self.ed_location = QLineEdit("Krishna")
        self.ed_lat = QLineEdit("")
        self.ed_lat.setPlaceholderText("Optional (auto-resolved for districts)")
        self.ed_lon = QLineEdit("")
        self.ed_lon.setPlaceholderText("Optional")

        self.btn_location = QPushButton("📍 Use Current Location")
        self.btn_location.setObjectName("SecondaryBtn")
        self.btn_location.clicked.connect(self._request_current_location)
        self.lbl_location_status = QLabel("Location is not accessed unless you request it.")
        self.lbl_location_status.setWordWrap(True)

        btn_fetch = QPushButton("🌐 Fetch Live Open-Meteo Weather")
        btn_fetch.setObjectName("SecondaryBtn")
        btn_fetch.clicked.connect(self._fetch_live)
        btn_nasa = QPushButton("🛰️ Import NASA POWER 30-day history")
        btn_nasa.setObjectName("SecondaryBtn")
        btn_nasa.clicked.connect(self._fetch_nasa_history)

        self.sp_temp = QDoubleSpinBox(); self.sp_temp.setRange(-10.0, 55.0); self.sp_temp.setValue(28.5); self.sp_temp.setSuffix(" °C")
        self.sp_rh = QDoubleSpinBox(); self.sp_rh.setRange(5.0, 100.0); self.sp_rh.setValue(74.0); self.sp_rh.setSuffix(" %")
        self.sp_rain = QDoubleSpinBox(); self.sp_rain.setRange(0.0, 500.0); self.sp_rain.setValue(12.0); self.sp_rain.setSuffix(" mm")
        self.sp_wind = QDoubleSpinBox(); self.sp_wind.setRange(0.0, 150.0); self.sp_wind.setValue(8.0); self.sp_wind.setSuffix(" km/h")
        self.cmb_source_type = QComboBox()
        self.cmb_source_type.addItems(["Manual Entry", "Forecast", "Historical"])

        form.addRow("District / Location:", self.ed_location)
        form.addRow("Latitude (optional):", self.ed_lat)
        form.addRow("Longitude (optional):", self.ed_lon)
        form.addRow("", self.btn_location)
        form.addRow("Location status:", self.lbl_location_status)
        form.addRow("", btn_fetch)
        form.addRow("", btn_nasa)
        form.addRow("Temperature:", self.sp_temp)
        form.addRow("Relative Humidity:", self.sp_rh)
        form.addRow("Rainfall / Precip:", self.sp_rain)
        form.addRow("Wind Speed:", self.sp_wind)
        form.addRow("Source Classification:", self.cmb_source_type)
        f_lay.addLayout(form)

        btn_row = QHBoxLayout()
        btn_save_manual = QPushButton("Save Manual / Offline Record")
        btn_save_manual.setObjectName("PrimaryBtn")
        btn_save_manual.clicked.connect(self._save_manual)
        btn_next = QPushButton("Next: Disease Risk Prediction →")
        btn_next.setObjectName("AccentBtn")
        btn_next.clicked.connect(lambda: self.ctx.go_to_page(9))
        btn_row.addWidget(btn_save_manual)
        btn_row.addWidget(btn_next)
        f_lay.addLayout(btn_row)
        mid_row.addWidget(form_card, 1)

        # Right Forecast / Trend Chart
        chart_card = CardFrame("AgriCard")
        c_lay = QVBoxLayout(chart_card)
        c_lay.setContentsMargins(12, 10, 12, 10)
        c_top = QHBoxLayout()
        c_title = QLabel("5-Day Forecast / Recent Weather Trend")
        c_title.setObjectName("CardTitle")
        self.lbl_badge = make_badge("Manual Entry", "Yellow")
        c_top.addWidget(c_title)
        c_top.addStretch()
        c_top.addWidget(self.lbl_badge)
        c_lay.addLayout(c_top)
        self.chart = MplCanvas(width=5.4, height=3.0, dpi=100)
        c_lay.addWidget(self.chart)
        mid_row.addWidget(chart_card, 1)
        lay.addLayout(mid_row)

        # Weather History Table
        tbl_card = CardFrame("AgriCard")
        t_lay = QVBoxLayout(tbl_card)
        t_lay.setContentsMargins(14, 12, 14, 12)
        t_title = QLabel("Saved Weather Records")
        t_title.setObjectName("CardTitle")
        self.tbl_weather = QTableWidget(0, 7)
        self.tbl_weather.setHorizontalHeaderLabels([
            "Recorded At", "Location", "Temp (°C)", "Humidity (%)", "Rainfall (mm)", "Source Type", "Provider"
        ])
        self.tbl_weather.horizontalHeader().setStretchLastSection(True)
        self.tbl_weather.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_weather.setMinimumHeight(160)
        t_lay.addWidget(t_title)
        t_lay.addWidget(self.tbl_weather)
        lay.addWidget(tbl_card)

        scroll.setWidget(root)
        outer.addWidget(scroll)

    def _fetch_live(self) -> None:
        loc = self.ed_location.text().strip() or "Krishna"
        lat = float(self.ed_lat.text()) if self.ed_lat.text().strip() else None
        lon = float(self.ed_lon.text()) if self.ed_lon.text().strip() else None
        try:
            res = fetch_open_meteo_weather(loc, lat, lon)
            wid = self.ctx.db.save_weather_record(res)
            self.sp_temp.setValue(res["temperature_c"])
            self.sp_rh.setValue(res["humidity_pct"])
            self.sp_rain.setValue(res["rainfall_mm"])
            self.sp_wind.setValue(res["wind_kmh"])
            self._plot_forecast(res.get("forecast_days", []))
            self.ctx.set_weather_id(wid)
            QMessageBox.information(self, "Live Weather Updated", f"Retrieved live Open-Meteo data for {res['location_name']}.")
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Offline / Fetch Unavailable",
                f"Could not fetch live Open-Meteo weather ({exc}).\nYou can enter weather manually offline below.",
            )

    def _request_current_location(self) -> None:
        if self._location_request_pending:
            return
        consent = QMessageBox.question(
            self,
            "Allow location while using AgriPilot?",
            "AgriPilot will request your approximate location once while this app is open "
            "to fill the weather coordinates. It will not track you in the background. "
            "Coordinates are sent to Open-Meteo or NASA POWER only when you request weather "
            "and are saved with the resulting weather records.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if consent != QMessageBox.Yes:
            return

        self._location_request_pending = True
        permission = QLocationPermission()
        permission.setAvailability(QLocationPermission.Availability.WhenInUse)
        permission.setAccuracy(QLocationPermission.Accuracy.Approximate)
        permission_status = QCoreApplication.checkPermission(permission)
        if permission_status == Qt.PermissionStatus.Granted:
            self._start_location_request()
        elif permission_status == Qt.PermissionStatus.Undetermined:
            QCoreApplication.requestPermission(permission, self, self._on_location_permission)
        else:
            self._location_request_pending = False
            QMessageBox.information(
                self,
                "Location permission denied",
                "Allow location for AgriPilot in your device's privacy settings, then try again.",
            )

    def _on_location_permission(self, permission: QPermission) -> None:
        if permission.status() == Qt.PermissionStatus.Granted:
            self._start_location_request()
        else:
            self._location_request_pending = False
            QMessageBox.information(
                self,
                "Location permission denied",
                "Location was not accessed. You can enter coordinates manually or allow "
                "location for AgriPilot in your device's privacy settings.",
            )

    def _start_location_request(self) -> None:
        source = QGeoPositionInfoSource.createDefaultSource(self)
        if source is None:
            self._location_request_pending = False
            self.lbl_location_status.setText("No device location provider is available.")
            QMessageBox.warning(
                self,
                "Location unavailable",
                "No system location provider is available. Turn on Location Services in "
                "device settings, or enter coordinates manually.",
            )
            return

        self._position_source = source
        self.btn_location.setEnabled(False)
        self.lbl_location_status.setText("Waiting for an approximate location fix (up to 15 seconds)...")
        source.positionUpdated.connect(self._on_location_received)
        source.errorOccurred.connect(self._on_location_error)
        source.requestUpdate(15000)

    def _on_location_received(self, position) -> None:
        coordinate = position.coordinate()
        self._clear_position_source()
        if not coordinate.isValid():
            QMessageBox.warning(self, "Location unavailable", "The device returned an invalid location.")
            return

        self.ed_lat.setText(f"{coordinate.latitude():.6f}")
        self.ed_lon.setText(f"{coordinate.longitude():.6f}")
        self.ed_location.setText("Current location")
        self.lbl_location_status.setText(
            "Approximate coordinates are ready. They are sent only when you request weather."
        )

    def _on_location_error(self, _error) -> None:
        self._clear_position_source()
        self.lbl_location_status.setText("Location unavailable; check device location settings and try again.")
        QMessageBox.warning(
            self,
            "Location unavailable",
            "The device could not provide a location. Check that Location Services are on, "
            "that AgriPilot is allowed to use them, and try again.",
        )

    def _clear_position_source(self) -> None:
        source = self._position_source
        self._position_source = None
        self._location_request_pending = False
        self.btn_location.setEnabled(True)
        if source is not None:
            source.deleteLater()

    def _fetch_nasa_history(self) -> None:
        location = self.ed_location.text().strip() or "Krishna"
        try:
            if self.ed_lat.text().strip() and self.ed_lon.text().strip():
                latitude, longitude = float(self.ed_lat.text()), float(self.ed_lon.text())
            else:
                coordinates = resolve_coordinates(location)
                if coordinates is None:
                    raise ValueError("Could not resolve location; enter its latitude and longitude.")
                latitude, longitude, _ = coordinates
            records = fetch_nasa_power_history(latitude, longitude)
            for record in records:
                self.ctx.db.save_weather_record({
                    "location_name": location,
                    "latitude": latitude,
                    "longitude": longitude,
                    "temperature_c": record["temperature_c"],
                    "humidity_pct": record["humidity_pct"],
                    "rainfall_mm": record["rainfall_mm"],
                    "wind_kmh": 0.0,
                    "forecast_summary": f"NASA POWER observation date: {record['date']}",
                    "data_source_type": "Historical",
                    "provider_name": record["provider_name"],
                    "recorded_at": f"{record['date']} 12:00:00",
                })
            self.sp_temp.setValue(records[-1]["temperature_c"])
            self.sp_rh.setValue(records[-1]["humidity_pct"])
            self.sp_rain.setValue(records[-1]["rainfall_mm"])
            self._plot_forecast([
                {
                    "date": row["date"],
                    "temp_max": row["temperature_c"],
                    "precip_mm": row["rainfall_mm"],
                }
                for row in records
            ])
            self.ctx.set_weather_id(self.ctx.db.get_latest_weather()["weather_id"])
            QMessageBox.information(
                self,
                "NASA POWER History Imported",
                f"Imported {len(records)} daily historical observations from NASA POWER. "
                "These are gridded estimates, not local weather-station measurements.",
            )
        except Exception as exc:
            QMessageBox.warning(self, "NASA POWER unavailable", str(exc))

    def _save_manual(self) -> None:
        loc = self.ed_location.text().strip() or "Manual Field Entry"
        src_type = self.cmb_source_type.currentText()
        wid = self.ctx.db.save_weather_record({
            "location_name": loc,
            "temperature_c": self.sp_temp.value(),
            "humidity_pct": self.sp_rh.value(),
            "rainfall_mm": self.sp_rain.value(),
            "wind_kmh": self.sp_wind.value(),
            "forecast_summary": f"{src_type} weather values",
            "data_source_type": src_type,
            "provider_name": "Farmer / Local Gauge",
        })
        self.ctx.set_weather_id(wid)
        QMessageBox.information(self, "Saved", f"Saved {src_type} weather record for {loc}.")

    def _plot_forecast(self, days: list) -> None:
        ax = self.chart.ax
        ax.clear()
        if days:
            dates = [d["date"][5:] for d in days]
            tmax = [d["temp_max"] or 0 for d in days]
            rain = [d["precip_mm"] or 0 for d in days]
            ax.bar(dates, rain, color="#81D4FA", label="Precip (mm)")
            ax2 = ax.twinx()
            ax2.plot(dates, tmax, color="#EF6C00", marker="o", linewidth=2, label="Max Temp (°C)")
            ax.set_ylabel("Rain (mm)", fontsize=8)
            ax2.set_ylabel("Temp (°C)", fontsize=8)
            ax.set_title("Open-Meteo 5-Day Forecast", fontsize=9.5, fontweight="bold")
        else:
            hist = self.ctx.db.get_weather_history(8)[::-1]
            labels = [f"#{h['weather_id']}" for h in hist]
            temps = [h["temperature_c"] for h in hist]
            rhs = [h["humidity_pct"] for h in hist]
            ax.plot(labels, temps, marker="o", color="#EF6C00", label="Temp (°C)")
            ax.plot(labels, rhs, marker="s", color="#0288D1", label="Humidity (%)")
            ax.legend(fontsize=8)
            ax.set_title("Saved Weather Observations", fontsize=9.5, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

    def retranslate(self) -> None:
        self.lbl_heading.setText(f"🌤️ {self.ctx.translator.tr('nav_weather')}")

    def refresh(self) -> None:
        f = self.ctx.db.get_farmer(self.ctx.active_farmer_id) if self.ctx.active_farmer_id else None
        if f and not self.ed_location.text().strip():
            self.ed_location.setText(f["district"])

        w = self.ctx.db.get_latest_weather()
        if w:
            self.w_temp.update_data("Temperature", f"{w['temperature_c']:.1f} °C", w["location_name"])
            self.w_rh.update_data("Humidity", f"{w['humidity_pct']:.0f} %", f"Wind {w['wind_kmh']:.1f} km/h")
            self.w_rain.update_data("Rainfall", f"{w['rainfall_mm']:.1f} mm", w["forecast_summary"][:28])
            self.w_src.update_data("Source Type", w["data_source_type"], w["provider_name"])
            self.lbl_badge.setText(w["data_source_type"].upper())

        hist = self.ctx.db.get_weather_history(12)
        self.tbl_weather.setRowCount(len(hist))
        for i, h in enumerate(hist):
            self.tbl_weather.setItem(i, 0, QTableWidgetItem(h["recorded_at"]))
            self.tbl_weather.setItem(i, 1, QTableWidgetItem(h["location_name"]))
            self.tbl_weather.setItem(i, 2, QTableWidgetItem(f"{h['temperature_c']:.1f}"))
            self.tbl_weather.setItem(i, 3, QTableWidgetItem(f"{h['humidity_pct']:.0f}"))
            self.tbl_weather.setItem(i, 4, QTableWidgetItem(f"{h['rainfall_mm']:.1f}"))
            self.tbl_weather.setItem(i, 5, QTableWidgetItem(h["data_source_type"]))
            self.tbl_weather.setItem(i, 6, QTableWidgetItem(h["provider_name"]))
        self.tbl_weather.resizeColumnsToContents()
        self._plot_forecast([])
