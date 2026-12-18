import smtplib
from email.message import EmailMessage

SMTP_HOST = "localhost"
SMTP_PORT = 25
SENDER = "hello@portal.example.com"
smtp_factory = smtplib.SMTP


def send(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = SENDER, to, subject
    message.set_content(body)
    with smtp_factory(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.send_message(message)
