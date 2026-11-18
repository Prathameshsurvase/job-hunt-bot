import os
import smtplib
from email.message import EmailMessage


def send_email(subject, html, text):
    user, pwd = os.environ.get("GMAIL_ADDRESS"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pwd):
        raise RuntimeError("GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set; cannot send the digest")
    to = os.environ.get("DIGEST_TO") or user
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(user, pwd.replace(" ", ""))
        smtp.send_message(msg)
