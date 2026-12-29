"""AgriPilot Desktop Application Entry Point."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from database.db_manager import DatabaseManager
from services.asset_generator import ensure_all_assets
from services.connectivity import has_internet_connection
from services.i18n import AppContext, Translator
from ui.main_window import MainWindow
from ui.auth_dialog import AuthDialog, LanguageSelectionDialog


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def main() -> int:
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(sys.argv)
    app.setApplicationName("AgriPilot")
    app.setStyle("Fusion")

    if not has_internet_connection():
        QMessageBox.critical(
            None,
            "Internet connection required",
            "AgriPilot requires an active internet connection to start. "
            "Connect to the internet and reopen the application.",
        )
        return 1

    # Force clean light palette so Windows Dark Mode never overrides card/label contrast
    light_pal = QPalette()
    light_pal.setColor(QPalette.Window, QColor("#F4F9F4"))
    light_pal.setColor(QPalette.WindowText, QColor("#1E293B"))
    light_pal.setColor(QPalette.Base, QColor("#FFFFFF"))
    light_pal.setColor(QPalette.AlternateBase, QColor("#F1F8E9"))
    light_pal.setColor(QPalette.Text, QColor("#1E293B"))
    light_pal.setColor(QPalette.Button, QColor("#E8F5E9"))
    light_pal.setColor(QPalette.ButtonText, QColor("#1E293B"))
    app.setPalette(light_pal)

    base_dir = get_base_dir()
    qss_path = base_dir / "assets" / "styles" / "theme.qss"
    if qss_path.exists():
        app.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    # Ensure offline illustrations, crop cards & sample leaf images exist
    ensure_all_assets()

    # Initialize SQLite database (tables + catalogs + clearly labeled demo records)
    db = DatabaseManager()
    auth = AuthDialog(db)
    if auth.exec() != auth.DialogCode.Accepted or not auth.account:
        return 0
    language = auth.selected_language
    language_dialog = LanguageSelectionDialog(db, auth.account, language)
    if language_dialog.exec() == language_dialog.DialogCode.Accepted:
        language = language_dialog.selected_language
    else:
        return 0
    translator = Translator(default_lang=language)
    ctx = AppContext(db_manager=db, translator=translator)

    window = MainWindow(ctx)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
