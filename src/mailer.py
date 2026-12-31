from email.message import EmailMessage
import smtplib
from src.config import GMAIL_USER, GMAIL_APP_PASSWORD, RECIPIENT_EMAIL

def send_newsletter(html_body, text_body, subject):
    if not all((GMAIL_USER, GMAIL_APP_PASSWORD, RECIPIENT_EMAIL)):
        print("[mail] Missing Gmail credentials or recipient")
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = GMAIL_USER
    msg["To"] = RECIPIENT_EMAIL
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=25) as server:
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            server.send_message(msg)
        print("[mail] Edition sent")
        return True
    except Exception as error:
        print(f"[mail failed] {type(error).__name__}")
        return False