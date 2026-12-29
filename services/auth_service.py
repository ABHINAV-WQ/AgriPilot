"""Local account and OTP authentication service.

Production delivery uses SMTP email (`SMTP_*`) and/or SMS via Twilio
(`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`) or a generic
authenticated webhook (`SMS_WEBHOOK_URL`).

When `APP_ENV=production` is set, OTP issuance fails closed unless a delivery
provider actually delivers the code — development OTPs are never returned.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Dict, Optional, Tuple

import requests


def _utc_now() -> datetime:
    """Return naive UTC datetime without Python 3.13 utcnow() deprecation."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuthService:
    def __init__(self, db: object) -> None:
        self.db = db

    @staticmethod
    def is_production() -> bool:
        return os.getenv("APP_ENV", "development").strip().lower() == "production"

    @staticmethod
    def delivery_status() -> Dict[str, object]:
        email_ready = bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))
        twilio_ready = bool(
            os.getenv("TWILIO_ACCOUNT_SID")
            and os.getenv("TWILIO_AUTH_TOKEN")
            and os.getenv("TWILIO_FROM_NUMBER")
        )
        webhook_ready = bool(os.getenv("SMS_WEBHOOK_URL"))
        sms_ready = twilio_ready or webhook_ready
        return {
            "production": AuthService.is_production(),
            "email_configured": email_ready,
            "sms_configured": sms_ready,
            "sms_provider": "twilio" if twilio_ready else ("webhook" if webhook_ready else None),
        }

    @staticmethod
    def _hash(salt: str, value: str) -> str:
        return hashlib.sha256((salt + ":" + value).encode("utf-8")).hexdigest()

    def find_user(self, username_or_contact: str) -> Optional[sqlite3.Row]:
        value = username_or_contact.strip()
        with self.db.connect() as conn:
            return conn.execute(
                """SELECT * FROM users
                   WHERE username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE OR mobile_number = ?""",
                (value, value, value),
            ).fetchone()

    def register(self, username: str, full_name: str, email: str, mobile: str,
                 preferred_language: str = "en") -> Tuple[bool, str, Optional[int]]:
        username = username.strip()
        email = email.strip().lower()
        mobile = "".join(ch for ch in mobile.strip() if ch.isdigit() or ch == "+")
        if not username or not full_name.strip() or not email or not mobile:
            return False, "All registration fields are required.", None
        if len(username) < 3 or "@" not in email or len(mobile) < 8:
            return False, "Enter valid username, email and mobile number.", None
        with self.db.connect() as conn:
            exists = conn.execute(
                """SELECT user_id FROM users
                   WHERE username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE OR mobile_number = ?""",
                (username, email, mobile),
            ).fetchone()
            if exists:
                return False, "Username, email or mobile number is already registered.", None
            cur = conn.execute(
                """INSERT INTO users
                   (username, full_name, email, mobile_number, preferred_language)
                   VALUES (?, ?, ?, ?, ?)""",
                (username, full_name.strip(), email, mobile, preferred_language),
            )
            return True, "Account registered.", cur.lastrowid

    def issue_otp(self, user_id: Optional[int], contact_type: str, contact_value: str,
                  purpose: str) -> Tuple[bool, str, Optional[str]]:
        now = _utc_now()
        resend_at = now + timedelta(seconds=60)
        with self.db.connect() as conn:
            recent = conn.execute(
                """SELECT otp_id, resend_available_at, attempts FROM otp_verifications
                   WHERE contact_value = ? AND purpose = ? AND used_at IS NULL
                   ORDER BY otp_id DESC LIMIT 1""",
                (contact_value, purpose),
            ).fetchone()
            if recent:
                try:
                    recent_resend = datetime.fromisoformat(recent["resend_available_at"])
                except ValueError:
                    recent_resend = now
                if recent_resend > now:
                    return False, "Please wait before requesting another OTP.", None

            otp = f"{secrets.randbelow(1000000):06d}"
            salt = secrets.token_hex(16)
            conn.execute(
                """UPDATE otp_verifications SET used_at = COALESCE(used_at, datetime('now'))
                   WHERE contact_value = ? AND purpose = ? AND used_at IS NULL""",
                (contact_value, purpose),
            )
            cur = conn.execute(
                """INSERT INTO otp_verifications
                   (user_id, contact_type, contact_value, purpose, otp_salt, otp_hash,
                    expires_at, resend_available_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    user_id, contact_type, contact_value, purpose, salt,
                    self._hash(salt, otp),
                    (now + timedelta(minutes=10)).isoformat(),
                    resend_at.isoformat(),
                ),
            )
            otp_id = cur.lastrowid

        delivered = self._deliver_otp(contact_type, contact_value, otp)
        if delivered:
            return True, "OTP delivered successfully.", None
        if self.is_production():
            # Fail closed: invalidate undelivered OTP and never expose it in production
            with self.db.connect() as conn:
                conn.execute(
                    "UPDATE otp_verifications SET used_at = datetime('now') WHERE otp_id = ?",
                    (otp_id,),
                )
            return (
                False,
                f"Production mode: {contact_type.upper()} OTP delivery failed or is not configured. "
                "Configure SMTP_* or TWILIO_*/SMS_WEBHOOK_URL before signing in.",
                None,
            )
        return True, "Development mode: no delivery provider configured.", otp

    def _deliver_otp(self, contact_type: str, contact_value: str, otp: str) -> bool:
        if contact_type == "email" and os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"):
            try:
                msg = EmailMessage()
                msg["Subject"] = "AgriPilot verification code"
                msg["From"] = os.environ["SMTP_FROM"]
                msg["To"] = contact_value
                msg.set_content(f"Your AgriPilot verification code is {otp}. It expires in 10 minutes.")
                with smtplib.SMTP(
                    os.environ["SMTP_HOST"],
                    int(os.getenv("SMTP_PORT", "587")),
                    timeout=10,
                ) as server:
                    if os.getenv("SMTP_USE_TLS", "1") == "1":
                        server.starttls()
                    if os.getenv("SMTP_USERNAME"):
                        server.login(os.environ["SMTP_USERNAME"], os.environ.get("SMTP_PASSWORD", ""))
                    server.send_message(msg)
                return True
            except Exception:
                return False

        if contact_type == "sms":
            sid = os.getenv("TWILIO_ACCOUNT_SID")
            token = os.getenv("TWILIO_AUTH_TOKEN")
            sender = os.getenv("TWILIO_FROM_NUMBER")
            body = f"Your AgriPilot verification code is {otp}. It expires in 10 minutes."
            if sid and token and sender:
                try:
                    resp = requests.post(
                        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                        auth=(sid, token),
                        data={"From": sender, "To": contact_value, "Body": body},
                        timeout=10,
                    )
                    return 200 <= resp.status_code < 300
                except Exception:
                    return False

            webhook = os.getenv("SMS_WEBHOOK_URL")
            if webhook:
                headers = {"Content-Type": "application/json"}
                wh_token = os.getenv("SMS_WEBHOOK_TOKEN")
                if wh_token:
                    headers["Authorization"] = f"Bearer {wh_token}"
                try:
                    resp = requests.post(
                        webhook,
                        headers=headers,
                        json={"to": contact_value, "message": body, "purpose": "otp"},
                        timeout=10,
                    )
                    return 200 <= resp.status_code < 300
                except Exception:
                    return False
        return False

    def verify_otp(
        self,
        contact_value: str,
        purpose: str,
        entered: str,
        create_session: bool = True,
    ) -> Tuple[bool, str, Optional[int]]:
        now = _utc_now()
        with self.db.connect() as conn:
            row = conn.execute(
                """SELECT * FROM otp_verifications
                   WHERE contact_value = ? AND purpose = ? AND used_at IS NULL
                   ORDER BY otp_id DESC LIMIT 1""",
                (contact_value, purpose),
            ).fetchone()
            if not row:
                return False, "No active OTP request found.", None
            if datetime.fromisoformat(row["expires_at"]) < now:
                conn.execute("UPDATE otp_verifications SET used_at = datetime('now') WHERE otp_id = ?", (row["otp_id"],))
                return False, "OTP has expired.", None
            if row["attempts"] >= 5:
                conn.execute("UPDATE otp_verifications SET used_at = datetime('now') WHERE otp_id = ?", (row["otp_id"],))
                return False, "Maximum OTP attempts reached.", None
            if not secrets.compare_digest(row["otp_hash"], self._hash(row["otp_salt"], entered.strip())):
                conn.execute("UPDATE otp_verifications SET attempts = attempts + 1 WHERE otp_id = ?", (row["otp_id"],))
                return False, "Invalid OTP.", None
            conn.execute("UPDATE otp_verifications SET used_at = datetime('now') WHERE otp_id = ?", (row["otp_id"],))
            user_id = row["user_id"]
        if user_id and create_session:
            self.create_session(user_id, expires_in=timedelta(minutes=30))
        return True, "OTP verified.", user_id

    def create_session(self, user_id: int, expires_in: timedelta) -> str:
        now = _utc_now()
        session_id = secrets.token_urlsafe(32)
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO sessions (session_id, user_id, expires_at) VALUES (?, ?, ?)",
                (session_id, user_id, (now + expires_in).isoformat()),
            )
        return session_id

    def revoke_session(self, session_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE session_id = ? AND revoked_at IS NULL",
                (_utc_now().isoformat(), session_id),
            )
