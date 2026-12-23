import os
import sendgrid
from sendgrid.helpers.mail import Mail
from bs4 import BeautifulSoup


def parse_inbound_email(form_data) -> dict | None:
    """Parse SendGrid Inbound Parse webhook payload."""
    sender = form_data.get("from", "")
    subject = form_data.get("subject", "No Subject")
    text = form_data.get("text", "")
    html = form_data.get("html", "")

    # Prefer plain text; fall back to stripping HTML
    if not text and html:
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(separator="\n")

    if not text or len(text.strip()) < 100:
        return None  # Too short to be a real article

    return {
        "sender": sender,
        "subject": subject,
        "text": text.strip(),
    }


def send_digest_email(html: str, plain: str, subject: str):
    # SendGrid's free trial ended and it now rejects sends (401), so send through
    # Gmail SMTP with an app password when one is configured.
    if os.environ.get("GMAIL_APP_PASSWORD"):
        return _send_via_gmail(html, plain, subject)
    sg = sendgrid.SendGridAPIClient(api_key=os.environ["SENDGRID_API_KEY"])
    message = Mail(
        from_email=os.environ["SENDGRID_FROM_EMAIL"],
        to_emails=os.environ["DIGEST_TO_EMAIL"],
        subject=subject,
        html_content=html,
        plain_text_content=plain,
    )
    sg.send(message)


def _send_via_gmail(html: str, plain: str, subject: str):
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    sender = os.environ.get("GMAIL_ADDRESS") or os.environ["DIGEST_TO_EMAIL"]
    password = os.environ["GMAIL_APP_PASSWORD"].replace(" ", "")
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = os.environ["DIGEST_TO_EMAIL"]
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(sender, password)
        smtp.send_message(msg)
