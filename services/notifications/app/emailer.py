"""Email backends. EMAIL_BACKEND=log (default) | ses"""
import logging
import os
from typing import Protocol

log = logging.getLogger("emailer")


class Backend(Protocol):
    name: str
    def send(self, to: str, subject: str, body: str) -> None: ...


class LogBackend:
    name = "log"

    def send(self, to: str, subject: str, body: str) -> None:
        log.info("email (log backend)", extra={"to": to, "subject": subject})


class SesBackend:
    name = "ses"

    def __init__(self) -> None:
        import boto3  # lazy import
        self.sender = os.environ["SES_SENDER"]
        self.client = boto3.client("ses", region_name=os.getenv("AWS_REGION", "ap-south-1"))

    def send(self, to: str, subject: str, body: str) -> None:
        self.client.send_email(
            Source=self.sender,
            Destination={"ToAddresses": [to]},
            Message={"Subject": {"Data": subject}, "Body": {"Text": {"Data": body}}},
        )


def get_backend() -> Backend:
    return SesBackend() if os.getenv("EMAIL_BACKEND", "log") == "ses" else LogBackend()
