"""Reusable visual UI widgets for AgriPilot."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Optional, Tuple

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


BASE_DIR = Path(__file__).resolve().parent.parent


def load_pixmap(rel_or_abs_path: str, width: int = 120, height: int = 80) -> QPixmap:
    p = Path(rel_or_abs_path)
    if not p.is_absolute():
        p = BASE_DIR / p
    if p.exists() and p.is_file():
        pm = QPixmap(str(p))
        if not pm.isNull():
            return pm.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pm = QPixmap(width, height)
    pm.fill(QColor("#E8F5E9"))
    return pm


def apply_soft_shadow(widget: QWidget, blur: int = 16, y_offset: int = 3) -> None:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y_offset)
    shadow.setColor(QColor(27, 94, 32, 28))
    widget.setGraphicsEffect(shadow)


class CardFrame(QFrame):
    """Rounded card container with soft shadow."""

    def __init__(self, object_name: str = "AgriCard", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        apply_soft_shadow(self)


class StatCard(CardFrame):
    """Colorful dashboard KPI card with accent strip, icon, value, and subtitle."""

    def __init__(
        self,
        title: str,
        value: str,
        subtitle: str,
        accent_hex: str = "#2E7D32",
        bg_hex: str = "#FFFFFF",
        icon_text: str = "🌱",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__("AgriCard", parent)
        self.setStyleSheet(
            f"QFrame#AgriCard {{ background-color: {bg_hex}; border: 1px solid #DCEBDC; "
            f"border-left: 6px solid {accent_hex}; border-radius: 14px; }}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)

        top = QHBoxLayout()
        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet("color: #475569; font-weight: 600; font-size: 12px;")
        lbl_icon = QLabel(icon_text)
        lbl_icon.setStyleSheet("font-size: 20px;")
        top.addWidget(self.lbl_title)
        top.addStretch()
        top.addWidget(lbl_icon)

        self.lbl_value = QLabel(value)
        self.lbl_value.setStyleSheet(f"color: {accent_hex}; font-size: 24px; font-weight: 800;")
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setStyleSheet("color: #64748B; font-size: 11px;")
        self.lbl_sub.setWordWrap(True)

        lay.addLayout(top)
        lay.addWidget(self.lbl_value)
        lay.addWidget(self.lbl_sub)

    def update_data(self, title: str, value: str, subtitle: str) -> None:
        self.lbl_title.setText(title)
        self.lbl_value.setText(value)
        self.lbl_sub.setText(subtitle)


def make_badge(text: str, status_color: str = "Green") -> QLabel:
    palette = {
        "Green": ("#E8F5E9", "#1B5E20", "#81C784"),
        "Yellow": ("#FFF8E1", "#8D6E00", "#FFD54F"),
        "Orange": ("#FFF3E0", "#E65100", "#FFB74D"),
        "Red": ("#FFEBEE", "#B71C1C", "#EF9A9A"),
        "Blue": ("#E3F2FD", "#01579B", "#81D4FA"),
    }
    bg, fg, border = palette.get(status_color, palette["Blue"])
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet(
        f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
        "border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 11.5px;"
    )
    return lbl


class MplCanvas(FigureCanvasQTAgg):
    """Embedded Matplotlib canvas for interactive/dynamic agricultural charts."""

    def __init__(self, width: float = 5.5, height: float = 3.2, dpi: int = 100) -> None:
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor="#FFFFFF")
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)


class NutrientGaugeWidget(QWidget):
    """Visual colored horizontal gauge bar for soil parameters."""

    def __init__(
        self,
        title: str,
        value: float,
        min_val: float,
        max_val: float,
        unit: str,
        status_color: str = "Green",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.value = value
        self.min_val = min_val
        self.max_val = max_val
        self.unit = unit
        self.status_color = status_color
        self.setMinimumHeight(64)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        bar_x, bar_y, bar_w, bar_h = 8, 28, max(80, w - 16), 16

        # Title + Value
        painter.setPen(QColor("#1E293B"))
        painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
        painter.drawText(8, 18, f"{self.title}: {self.value:.2f} {self.unit}")

        # Gradient zone background
        zones = [
            (0.0, 0.25, QColor("#EF9A9A")),
            (0.25, 0.45, QColor("#FFD54F")),
            (0.45, 0.78, QColor("#81C784")),
            (0.78, 1.0, QColor("#FFB74D")),
        ]
        for s, e, col in zones:
            x0 = bar_x + int(s * bar_w)
            zw = max(2, int((e - s) * bar_w))
            painter.fillRect(x0, bar_y, zw, bar_h, col)

        painter.setPen(QPen(QColor("#94A3B8"), 1))
        painter.drawRoundedRect(bar_x, bar_y, bar_w, bar_h, 4, 4)

        # Marker
        ratio = (self.value - self.min_val) / max(1e-6, (self.max_val - self.min_val))
        ratio = max(0.0, min(1.0, ratio))
        mx = bar_x + int(ratio * bar_w)
        color_map = {
            "Green": QColor("#1B5E20"),
            "Yellow": QColor("#F57F17"),
            "Orange": QColor("#E65100"),
            "Red": QColor("#B71C1C"),
        }
        painter.setBrush(color_map.get(self.status_color, QColor("#1B5E20")))
        painter.setPen(QPen(Qt.white, 2))
        painter.drawEllipse(mx - 7, bar_y - 3, 14, 22)


class WorkflowFlowchartWidget(CardFrame):
    """Visual clickable 12-module connected flowchart."""

    STEPS: List[Tuple[int, str, str]] = [
        (1, "1. Farmer", "👨‍🌾"),
        (2, "2. Land", "🗺️"),
        (3, "3. Soil Test", "🧪"),
        (4, "4. Soil Health", "📊"),
        (5, "5. Suitability", "✅"),
        (6, "6. ML Crop", "🤖"),
        (7, "7. Fertilizer", "🧺"),
        (8, "8. Weather", "🌤️"),
        (9, "9. Disease Risk", "⚠️"),
        (10, "10. Leaf CNN", "🍃"),
        (11, "11. Cultivation", "🌾"),
        (12, "12. PDF Report", "📄"),
    ]

    def __init__(self, on_navigate: Callable[[int], None], parent: Optional[QWidget] = None) -> None:
        super().__init__("CreamCard", parent)
        self.on_navigate = on_navigate
        self.buttons: dict[int, QPushButton] = {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        title = QLabel("Connected AgriPilot Workflow (Click any step to jump)")
        title.setObjectName("CardTitle")
        lay.addWidget(title)

        grid = QGridLayout()
        grid.setSpacing(8)
        for idx, (page_idx, label, icon) in enumerate(self.STEPS):
            row = idx // 6
            col = idx % 6
            btn = QPushButton(f"{icon}\n{label}")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(54)
            btn.clicked.connect(lambda _=False, p=page_idx: self.on_navigate(p))
            self.buttons[page_idx] = btn
            grid.addWidget(btn, row, col)
        lay.addLayout(grid)
        self.update_states({})

    def update_states(self, completed_map: dict[int, bool]) -> None:
        for page_idx, btn in self.buttons.items():
            done = completed_map.get(page_idx, False)
            if done:
                btn.setStyleSheet(
                    "QPushButton { background-color: #E8F5E9; color: #1B5E20; border: 2px solid #43A047; "
                    "border-radius: 10px; font-weight: 700; font-size: 11.5px; }"
                    "QPushButton:hover { background-color: #C8E6C9; }"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton { background-color: #FFFFFF; color: #334155; border: 1.5px solid #CBD5E1; "
                    "border-radius: 10px; font-weight: 600; font-size: 11.5px; }"
                    "QPushButton:hover { background-color: #E3F2FD; border-color: #0288D1; }"
                )
