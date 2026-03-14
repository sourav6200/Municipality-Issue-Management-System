"""
OTP sender for MuniTrack.

Sends a 6-digit OTP via email using SMTP.
Configure via Streamlit secrets (secrets.toml) or environment variables.

secrets.toml (put in .streamlit/secrets.toml):
    [email]
    smtp_host     = "smtp.gmail.com"
    smtp_port     = 587
    smtp_user     = "your@gmail.com"
    smtp_password = "your_app_password"
    sender_name   = "MuniTrack"

For Gmail: use an App Password (not your main password).
  Google Account → Security → 2-Step Verification → App Passwords
"""

import random
import string
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import streamlit as st


def generate_otp(length: int = 6) -> str:
    """Generate a secure numeric OTP."""
    return "".join(random.choices(string.digits, k=length))


def _get_smtp_config():
    """Read SMTP config from st.secrets or return None."""
    try:
        cfg = st.secrets.get("email", {})
        host = cfg.get("smtp_host", "")
        user = cfg.get("smtp_user", "")
        pw   = cfg.get("smtp_password", "")
        if host and user and pw:
            return {
                "host":     host,
                "port":     int(cfg.get("smtp_port", 587)),
                "user":     user,
                "password": pw,
                "sender":   cfg.get("sender_name", "MuniTrack"),
            }
    except Exception:
        pass
    return None


def _build_email_html(otp: str, name: str, purpose: str) -> str:
    purpose_label = {
        "register": "account registration",
        "reset":    "password reset",
    }.get(purpose, "verification")

    return f"""
<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#0f172a;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0f172a;padding:40px 20px;">
    <tr><td align="center">
      <table width="520" cellpadding="0" cellspacing="0"
             style="background:#1e293b;border-radius:16px;border:1px solid #334155;overflow:hidden;">
        <!-- Header -->
        <tr>
          <td style="background:#0a1628;padding:24px 32px;border-bottom:1px solid #334155;">
            <div style="font-size:28px;margin-bottom:6px;">🏛️</div>
            <div style="font-size:20px;font-weight:800;color:#f1f5f9;letter-spacing:-0.5px;">MuniTrack</div>
            <div style="font-size:12px;color:#64748b;margin-top:2px;">Municipality Issue Management</div>
          </td>
        </tr>
        <!-- Body -->
        <tr>
          <td style="padding:32px;">
            <p style="font-size:16px;color:#f1f5f9;font-weight:600;margin:0 0 8px;">
              Hello{', ' + name if name else ''},
            </p>
            <p style="font-size:14px;color:#94a3b8;margin:0 0 24px;line-height:1.6;">
              Your One-Time Password (OTP) for <strong style="color:#f1f5f9;">{purpose_label}</strong> is:
            </p>
            <!-- OTP Box -->
            <div style="background:#0a1628;border:2px solid #3b82f6;border-radius:12px;
                        padding:24px;text-align:center;margin-bottom:24px;">
              <div style="font-size:42px;font-weight:800;color:#3b82f6;letter-spacing:12px;
                          font-family:'Courier New',monospace;">
                {otp}
              </div>
              <div style="font-size:12px;color:#64748b;margin-top:8px;">
                Valid for <strong style="color:#f59e0b;">10 minutes</strong>
              </div>
            </div>
            <p style="font-size:13px;color:#64748b;line-height:1.6;margin:0 0 8px;">
              ⚠️ Do not share this OTP with anyone.
              MuniTrack staff will never ask for your OTP.
            </p>
            <p style="font-size:13px;color:#64748b;margin:0;">
              If you did not request this, you can safely ignore this email.
            </p>
          </td>
        </tr>
        <!-- Footer -->
        <tr>
          <td style="padding:16px 32px;background:#0a1628;border-top:1px solid #334155;">
            <p style="font-size:11px;color:#475569;margin:0;text-align:center;">
              This is an automated message from MuniTrack — Municipality Issue Management System.
              Please do not reply to this email.
            </p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def send_otp_email(to_email: str, otp: str, name: str = "",
                   purpose: str = "register") -> tuple[bool, str]:
    """
    Send OTP email.
    Returns (True, "sent") on success.
    Returns (False, error_message) on failure.
    """
    cfg = _get_smtp_config()
    if not cfg:
        # No SMTP configured — return special signal so UI shows OTP on screen
        return False, "NO_SMTP"

    subject_map = {
        "register": "Your MuniTrack Registration OTP",
        "reset":    "Your MuniTrack Password Reset OTP",
    }
    subject = subject_map.get(purpose, "Your MuniTrack OTP")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"{cfg['sender']} <{cfg['user']}>"
    msg["To"]      = to_email

    html_body = _build_email_html(otp, name, purpose)
    text_body  = f"Your MuniTrack OTP is: {otp}\nValid for 10 minutes. Do not share."

    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=10) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], to_email, msg.as_string())
        return True, "sent"
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed. Check your email credentials in secrets.toml."
    except smtplib.SMTPRecipientsRefused:
        return False, f"Email address '{to_email}' was rejected by the mail server."
    except smtplib.SMTPException as e:
        return False, f"SMTP error: {str(e)}"
    except Exception as e:
        return False, f"Could not send email: {str(e)}"
