import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr


def send_otp_email(to_email, name, otp, expiry_minutes):
    host = os.environ.get("SMTP_HOST")
    if not host:
        # no SMTP configured (local dev): show the OTP in the console
        print(f"\n[DEV] Password reset OTP for {to_email}: {otp} (valid {expiry_minutes} min)\n", flush=True)
        return

    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")

    from_email = os.environ.get("SMTP_FROM") or user or "no-reply@smartsolar.local"
    from_name = os.environ.get("SMTP_FROM_NAME") or "Smart Solar"

    msg = EmailMessage()
    msg["Subject"] = "Your Smart Solar password reset code"
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = to_email
    msg.set_content(
        f"Hi {name},\n\n"
        f"Your password reset code is: {otp}\n"
        f"It is valid for {expiry_minutes} minutes and can be used once.\n\n"
        "If you did not request this, you can ignore this email."
    )

    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15) as smtp:
            if user:
                smtp.login(user, password or "")
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls()
            if user:
                smtp.login(user, password or "")
            smtp.send_message(msg)
