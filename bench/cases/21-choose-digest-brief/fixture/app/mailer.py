"""Sends one message through the mail provider; raises MailError on a temporary refusal."""


class MailError(Exception):
    pass


def send(to: str, subject: str, body: str) -> None:
    raise NotImplementedError("wired to the provider in production")
