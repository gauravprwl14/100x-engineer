from app import admin
from app.http import HttpError, Request, Response

ROUTES = {
    ("POST", "/admin/login"): admin.login,
    ("GET", "/admin"): admin.home,
}


def handle(request: Request) -> Response:
    route = ROUTES.get((request.method, request.path))
    if route is None:
        return Response(404, "Not found")
    try:
        return route(request)
    except HttpError as error:
        return Response(error.status, error.message)
