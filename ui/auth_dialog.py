"""Registration, login and OTP gate for AgriPilot."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QComboBox,
    QGroupBox,
    QGridLayout,
    QScrollArea,
    QWidget,
)

from services.auth_service import AuthService
from services.languages import LANGUAGES


class AuthDialog(QDialog):
    def __init__(self, db: object, preferred_language: str = "en") -> None:
        super().__init__()
        self.db = db
        self.auth = AuthService(db)
        self.account = None
        self.selected_language = preferred_language
        self._otp_value = None
        self._otp_purpose = None
        self._otp_contact = None
        self._otp_user_id = None
        self.setWindowTitle("AgriPilot – Account Access")
        self.resize(560, 520)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        title = QLabel("Welcome to AgriPilot")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #1B5E20;")
        title.setAlignment(Qt.AlignCenter)
        root.addWidget(title)

        status = self.auth.delivery_status()
        mode_lbl = (
            "PRODUCTION OTP MODE"
            if status["production"]
            else "DEVELOPMENT MODE (configure SMTP_*/TWILIO_* & APP_ENV=production for live accounts)"
        )
        email_txt = "Email: Ready" if status["email_configured"] else "Email: Not configured"
        sms_txt = f"SMS: Ready ({status['sms_provider']})" if status["sms_configured"] else "SMS: Not configured"
        self.lbl_auth_mode = QLabel(f"{mode_lbl}  |  {email_txt}  |  {sms_txt}")
        self.lbl_auth_mode.setAlignment(Qt.AlignCenter)
        self.lbl_auth_mode.setWordWrap(True)
        self.lbl_auth_mode.setStyleSheet(
            "font-size: 11px; color: #1B5E20; background: #E8F5E9; padding: 6px; border-radius: 6px;"
            if status["production"]
            else "font-size: 11px; color: #8A5300; background: #FFF8E1; padding: 6px; border-radius: 6px;"
        )
        root.addWidget(self.lbl_auth_mode)

        self.mode = QComboBox()
        self.mode.addItem("New user registration", "register")
        self.mode.addItem("Existing user login", "login")
        self.mode.currentIndexChanged.connect(self._switch_mode)
        root.addWidget(self.mode)

        self.register_group = QGroupBox("Create account")
        reg = QFormLayout(self.register_group)
        self.username = QLineEdit()
        self.full_name = QLineEdit()
        self.email = QLineEdit()
        self.mobile = QLineEdit()
        self.mobile.setPlaceholderText("+91XXXXXXXXXX")
        self.language = QComboBox()
        for code, (english_name, native_name) in LANGUAGES.items():
            self.language.addItem(f"{native_name} — {english_name}", code)
        index = self.language.findData(self.selected_language)
        if index >= 0:
            self.language.setCurrentIndex(index)
        reg.addRow("Username:", self.username)
        reg.addRow("Full name:", self.full_name)
        reg.addRow("Email:", self.email)
        reg.addRow("Mobile with country code:", self.mobile)
        reg.addRow("Preferred language:", self.language)
        root.addWidget(self.register_group)

        self.login_group = QGroupBox("Returning user")
        login = QFormLayout(self.login_group)
        self.login_contact = QLineEdit()
        self.login_contact.setPlaceholderText("Registered email or mobile number")
        login.addRow("Email or mobile:", self.login_contact)
        self.login_group.hide()
        root.addWidget(self.login_group)

        self.btn_request = QPushButton("Send OTP")
        self.btn_request.clicked.connect(self._request_otp)
        root.addWidget(self.btn_request)

        otp_box = QGroupBox("OTP verification")
        otp_layout = QFormLayout(otp_box)
        self.otp = QLineEdit()
        self.otp.setMaxLength(6)
        self.otp.setPlaceholderText("6-digit OTP")
        otp_layout.addRow("OTP:", self.otp)
        self.lbl_dev = QLabel("")
        self.lbl_dev.setStyleSheet("color: #B26A00;")
        otp_layout.addRow(self.lbl_dev)
        self.btn_verify = QPushButton("Verify and Continue")
        self.btn_verify.clicked.connect(self._verify)
        otp_layout.addRow(self.btn_verify)
        root.addWidget(otp_box)

    def _switch_mode(self) -> None:
        register = self.mode.currentData() == "register"
        self.register_group.setVisible(register)
        self.login_group.setVisible(not register)
        self.lbl_dev.clear()

    def _request_otp(self) -> None:
        if self.mode.currentData() == "register":
            ok, message, user_id = self.auth.register(
                self.username.text(),
                self.full_name.text(),
                self.email.text(),
                self.mobile.text(),
                self.language.currentData(),
            )
            if not ok:
                QMessageBox.warning(self, "Registration", message)
                return
            contact_type = "email"
            contact_value = self.email.text().strip().lower()
            purpose = "register"
        else:
            contact = self.login_contact.text().strip()
            user = self.auth.find_user(contact)
            if not user:
                QMessageBox.warning(self, "Login", "No account matches this email or mobile number.")
                return
            contact_type = "email" if "@" in contact else "sms"
            contact_value = user["email"] if contact_type == "email" else user["mobile_number"]
            user_id = user["user_id"]
            purpose = "login"

        ok, message, dev_otp = self.auth.issue_otp(user_id, contact_type, contact_value, purpose)
        if not ok:
            QMessageBox.warning(self, "OTP", message)
            return
        self._otp_value = dev_otp
        self._otp_purpose = purpose
        self._otp_contact = contact_value
        self._otp_user_id = user_id
        if dev_otp:
            self.lbl_dev.setText(f"DEVELOPMENT MODE — OTP: {dev_otp}")
        else:
            self.lbl_dev.setText("OTP sent through the configured delivery provider.")
        QMessageBox.information(self, "OTP", message)

    def _verify(self) -> None:
        if not self._otp_contact:
            QMessageBox.warning(self, "OTP", "Request an OTP first.")
            return
        ok, message, user_id = self.auth.verify_otp(
            self._otp_contact, self._otp_purpose, self.otp.text()
        )
        if not ok:
            QMessageBox.warning(self, "OTP", message)
            return
        if not user_id:
            user_id = self._otp_user_id
        with self.db.connect() as conn:
            user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            QMessageBox.warning(self, "Login", "Account could not be loaded.")
            return
        self.account = dict(user)
        self.selected_language = user["preferred_language"]
        self.accept()


class LanguageSelectionDialog(QDialog):
    """Post-login choice for all scheduled Indian languages."""

    def __init__(self, db: object, user: dict, preferred_language: str = "en") -> None:
        super().__init__()
        self.db = db
        self.user = user
        self.selected_language = preferred_language
        self.setWindowTitle("Choose Your Preferred Language")
        self.resize(760, 620)
        root = QVBoxLayout(self)
        heading = QLabel("Choose Your Preferred Language")
        heading.setAlignment(Qt.AlignCenter)
        heading.setStyleSheet("font-size: 24px; font-weight: 700; color: #1B5E20;")
        root.addWidget(heading)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search language")
        self.search.textChanged.connect(self._filter)
        root.addWidget(self.search)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self.grid = QGridLayout(container)
        self.grid.setSpacing(10)
        self.buttons = {}
        self._build_cards()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        continue_btn = QPushButton("Continue")
        continue_btn.clicked.connect(self._continue)
        root.addWidget(continue_btn)

    def _build_cards(self) -> None:
        row = col = 0
        ordered = [("en", LANGUAGES["en"])] + [
            (code, meta) for code, meta in LANGUAGES.items() if code != "en"
        ]
        for code, (english_name, native_name) in ordered:
            button = QPushButton(f"{native_name}\n{english_name}")
            button.setCheckable(True)
            button.setMinimumHeight(70)
            button.clicked.connect(lambda _=False, c=code: self._select(c))
            if code == self.selected_language:
                button.setChecked(True)
            self.buttons[code] = button
            self.grid.addWidget(button, row, col)
            col += 1
            if col >= 3:
                col = 0
                row += 1

    def _select(self, code: str) -> None:
        self.selected_language = code
        for lang_code, button in self.buttons.items():
            button.setChecked(lang_code == code)

    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        for code, button in self.buttons.items():
            english_name, native_name = LANGUAGES[code]
            visible = not needle or needle in english_name.lower() or needle in native_name.lower()
            button.setVisible(visible)

    def _continue(self) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE users SET preferred_language = ?, updated_at = datetime('now') WHERE user_id = ?",
                (self.selected_language, self.user["user_id"]),
            )
        self.accept()
