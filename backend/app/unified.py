"""Unified local RentWise application."""

from .submission import create_submission_app
from .admin.web import create_admin_web_app


class UnifiedRentWiseApp:

    def __init__(self):
        self.public_app = create_submission_app()
        self.admin_app = create_admin_web_app()

    async def __call__(self, scope, receive, send):

        path = scope.get("path", "")

        if (
            path == "/admin"
            or path.startswith("/admin/")
            or path == "/api/admin"
            or path.startswith("/api/admin/")
        ):
            await self.admin_app(scope, receive, send)
        else:
            await self.public_app(scope, receive, send)


def create_unified_app():
    return UnifiedRentWiseApp()
