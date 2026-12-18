from dataclasses import dataclass, field


@dataclass
class Request:
    method: str = "GET"
    path: str = "/"
    form: dict = field(default_factory=dict)
    cookies: dict = field(default_factory=dict)


@dataclass
class Response:
    status: int
    body: str = ""
    headers: dict = field(default_factory=dict)


class HttpError(Exception):
    status = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadRequest(HttpError):
    status = 400


class Unauthorized(HttpError):
    status = 401


class Forbidden(HttpError):
    status = 403
