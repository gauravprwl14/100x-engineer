"""Job handlers that send email. Importing this module registers them."""
from app import jobs, mailer


@jobs.handler("password_reset_email")
def send_password_reset(payload: dict) -> None:
    mailer.send(payload["email"], "Reset your password",
                f"Use this link to choose a new password: {payload['link']}")
